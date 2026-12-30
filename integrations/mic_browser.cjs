const {chromium} = require("playwright")
const assert = require("node:assert/strict")
const {readFileSync} = require("node:fs")

// Isolate browser buffer preparation from model timing. No playback or real audio.
async function bufferStudy(p) {
  return p.evaluate(() => {
    const context = new OfflineAudioContext(1, 1, 22050)
    const data = {rate:22050, pcm:btoa(Array.from({length:22050*2*5},
      (_,i)=>String.fromCharCode((i*37)%256)).join(""))}
    function baseline() {
      const bytes = Uint8Array.from(atob(data.pcm), c=>c.charCodeAt(0))
      const b = context.createBuffer(1,bytes.length/2,data.rate)
      b.copyToChannel(Float32Array.from(new Int16Array(bytes.buffer),x=>x/32768),0)
      return b
    }
    const current = ()=>voiceBuffer(context,data)
    const expected = baseline().getChannelData(0)
    const matches = ()=>current().getChannelData(0).every((x,i)=>x===expected[i])
    if (!matches()) throw new Error("Audio mismatch")
    const native = Uint8Array.fromBase64
    Uint8Array.fromBase64 = undefined
    if (!matches()) throw new Error("Fallback mismatch")
    Uint8Array.fromBase64 = native
    const times = [[],[]], implementations = [baseline,current]
    for (let i=0;i<24;i++) {
      for (const j of (i%2 ? [0,1] : [1,0])) {
        const start = performance.now()
        implementations[j]()
        times[j].push(performance.now()-start)
      }
    }
    return times.map(group=>{
      group.sort((a,b)=>a-b)
      return [group[11],group[22]].map(ms=>Number(ms.toFixed(2)))
    })
  })
}

async function check() {
  const [url, rate, backend] = process.argv.slice(2)
  assert.match(url, /^http:\/\/127\.0\.0\.1:\d+$/)
  const browser = await chromium.launch({channel:"chrome",args:[
    "--disable-background-networking","--mute-audio","--use-fake-device-for-media-stream"
  ]})
  try {
    const p = await browser.newPage({viewport:{width:390,height:844}})
    let external = 0, requests = 0, checks = 0
    const results = []
    let release, pending, verified
    const delayed = new Promise(resolve=>{ release = resolve })
    await p.route("**/*",r=>{
      if (r.request().url().startsWith(url+"/")) return r.continue()
      external++
      return r.abort()
    })
    await p.addInitScript(({pcm,rate})=>{
      // A generated mono stream in memory. Never call the platform microphone.
      const play = AudioBufferSourceNode.prototype.start
      window.outputs = []
      window.captures = 0
      navigator.mediaDevices.getUserMedia = async () => {
        window.captures++
        const context = new AudioContext()
        await context.resume()
        const stream = context.createMediaStreamDestination()
        const samples = new Int16Array(Uint8Array.from(atob(pcm),c=>c.charCodeAt(0)).buffer)
        const b = context.createBuffer(1,samples.length,rate)
        // The second Start runs the same stream quietly through the real
        // worklet, resampler, loopback handler and recognizer.
        const peak = samples.reduce((v,x)=>Math.max(v,Math.abs(x)),0)
        const scale = window.captures===2 ? .006/peak : 1/32768
        b.copyToChannel(Float32Array.from(samples,x=>x*scale),0)
        const source = context.createBufferSource()
        source.buffer = b
        source.connect(stream)
        play.call(source)
        window.fixtureContext = context
        return window.trackStream = stream.stream
      }
      Object.defineProperty(navigator,"clipboard",{value:{writeText:async t=>{window.copied=t}}})
      AudioBufferSourceNode.prototype.start = function(...args) {
        if (this.context instanceof AudioContext) {
          window.outputs.push([document.querySelector("#heard").textContent,
                               document.querySelector("#translated").textContent,
                               this.buffer.getChannelData(0).some(x=>Math.abs(x)>.01)])
        }
        return play.apply(this,args)
      }
    },{pcm:readFileSync(0).toString("base64"),rate:Number(rate)})
    await p.route(url+"/phrase", async route=>{
      if (++requests === 1) await new Promise(resolve=>setTimeout(resolve,1500))
      const response = await route.fetch()
      results.push(await response.json())
      await route.fulfill({response})
    })
    await p.route(url+"/check",async route=>{
      const item = route.request().postDataJSON()
      assert(JSON.stringify(item) === JSON.stringify(results.at(-1)))
      if (++checks === 1) {
        pending = true
        await delayed
        await route.fulfill({json:{id:item.id, back:"stale", heard:"stale", flags:[]}}).catch(()=>{})
      } else {
        const response = await route.fetch()
        verified = await response.json()
        await route.fulfill({response})
      }
    })
    await p.goto(url)
    await p.waitForSelector("#start:enabled")
    const fits = ()=>p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)
    assert(await fits() && !await p.isVisible("#check") && !await p.evaluate(()=>window.trackStream))
    await p.click("#start")
    await p.waitForFunction(()=>window.outputs.length>=1)
    assert.equal(checks,0)
    await p.evaluate(()=>{ const b=document.querySelector("#check"); b.click(); b.click() })
    await p.waitForFunction(()=>window.outputs.length>=2)
    assert(pending && checks===1 && requests===2)
    release()
    const outputs = await p.evaluate(()=>window.outputs)
    assert(/hello/i.test(outputs[0][0]) && /weather/i.test(outputs[1][0]))
    assert(outputs[0][1] !== outputs[1][1] && results[0].id !== results[1].id)
    if (backend === "turbo") {
      assert(results.every(r=>r.voice.startsWith("QnVoice") && r.rate===22050))
      assert.notEqual(results[0].pcm, results[1].pcm)
    }
    assert(outputs.every(([,text,sound])=>/\p{Script=Arabic}/u.test(text) && sound))
    await p.click("#start")
    assert(await p.evaluate(()=>window.trackStream.getTracks().every(t=>t.readyState==="ended")))
    await p.evaluate(()=>window.fixtureContext.close())
    assert(!await p.isVisible("#meaning"))
    await p.click("#check")
    await p.waitForSelector("#meaning")
    assert(verified.heard && verified.back && /[a-z]/i.test(verified.back))
    assert((await p.textContent("#back")) === verified.back && checks===2)
    assert.equal(await p.getAttribute("#back","lang"),"en")
    assert.equal(await p.textContent("#kind"),"Voice translated back to English")
    assert(await p.evaluate(()=>window.outputs.length===2 && window.captures===1 && !window.copied))
    await p.click("summary")
    assert((await p.textContent("#comparison")) === verified.heard)
    assert.equal(await p.getAttribute("#comparison","dir"),"auto")
    assert.equal(await p.getAttribute("#comparison","lang"),"ur")
    const link = p.locator("#meaning a")
    assert.equal(await link.getAttribute("href"),"https://translate.google.com/")
    assert.equal(await link.getAttribute("referrerpolicy"),"no-referrer")
    assert.equal(await link.getAttribute("rel"),"noopener noreferrer")
    await p.click("#copy")
    assert((await p.evaluate(()=>window.copied))===verified.heard)
    assert(await fits())
    await p.setViewportSize({width:1200,height:900})
    assert(await fits())
    await p.click("#swap")
    assert.equal(await p.inputValue("#src"),"ur")
    assert(await p.evaluate(()=>!latest && !document.querySelector("#comparison").textContent))
    await p.click("#swap")
    await p.uncheck("#voice")
    await p.click("#start")
    await p.waitForSelector("#check")
    assert(/hello/i.test(await p.textContent("#heard")))
    assert(/\p{Script=Arabic}/u.test(await p.textContent("#translated")))
    await p.click("#start")
    await p.evaluate(()=>window.fixtureContext.close())
    await p.click("#check")
    await p.waitForSelector("#meaning")
    assert((await p.textContent("#kind")).startsWith("Text check only"))
    assert((await p.textContent("#reason")).includes("off"))
    await p.click("#copy")
    assert((await p.evaluate(()=>window.copied))===results.at(-1).target)
    assert(await p.evaluate(()=>window.outputs.length===2 && window.captures===2))
    await p.click("summary")
    await p.click("#clear")
    assert(await p.evaluate(()=>!latest && !document.querySelector("#heard").textContent))
    await p.selectOption("#src","eu")
    assert.equal(await p.inputValue("#dst"),"eu")
    assert(!await p.isVisible("#meaning"))
    await p.selectOption("#src","en")
    assert.equal(await p.inputValue("#dst"),"ur")
    const missing = await p.evaluate(()=>routes.en.find(code=>!voices.includes(code)))
    assert(missing)
    await p.selectOption("#dst",missing)
    assert(await p.isDisabled("#voice") && /Text only/.test(await p.textContent("#voiceText")))
    if (backend === "native") {
      await p.selectOption("#dst","es")
      assert(/macOS.*es-ES/.test(await p.textContent("#voiceText")))
      await p.check("#voice")
      await p.click("#start")
      await p.waitForFunction(()=>window.outputs.length===3)
      await p.click("#start")
      await p.evaluate(()=>window.fixtureContext.close())
      assert.match(results.at(-1).voice,/es-ES/)
      await p.click("#check")
      await p.waitForSelector("#meaning")
      assert(verified.heard && !verified.reason)
      assert(await p.evaluate(()=>window.outputs.length===3 && window.captures===3))
    }
    await p.evaluate(()=>{navigator.mediaDevices.getUserMedia=async()=>{throw new DOMException("Denied","NotAllowedError")}})
    await p.click("#start")
    await p.waitForFunction(()=>document.querySelector("#error").textContent.includes("Allow microphone"))
    assert.equal(await p.textContent("#start"),"Start microphone")
    console.log("5s buffer preparation p50/p95 ms, old then new", await bufferStudy(p))
    assert.equal(external,0)
    console.log("Passed normal and quiet muted streams, queue, Stop, stale check, Urdu voice to English, text fallback, copy, local requests, phone/desktop, swap and denial.")
  } finally {
    await browser.close()
  }
}
check().catch(e=>{console.error(e.name, e.stack.split("\n").filter(s=>s.includes("at check (")).map(s=>s.split(":").slice(-2).join(":")));process.exitCode=1})
