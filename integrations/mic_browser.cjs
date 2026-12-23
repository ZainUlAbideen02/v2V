const {chromium} = require("playwright")
const assert = require("node:assert/strict")

async function check() {
  const [url, fixture] = process.argv.slice(2)
  assert.match(url, /^http:\/\/127\.0\.0\.1:\d+$/)
  const browser = await chromium.launch({channel:"chrome",args:[
    "--disable-background-networking","--mute-audio","--use-fake-device-for-media-stream",
    "--use-fake-ui-for-media-stream","--use-file-for-fake-audio-capture="+fixture+"%noloop"
  ]})
  try {
    const p = await browser.newPage({viewport:{width:390,height:844}})
    await p.route("**/*",r=>r.request().url().startsWith(url+"/")?r.continue():r.abort())
    await p.addInitScript(()=>{
      const mic = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices)
      navigator.mediaDevices.getUserMedia = async opts => (window.trackStream = await mic(opts))
      const play = AudioBufferSourceNode.prototype.start
      window.outputs = []
      AudioBufferSourceNode.prototype.start = function(...args) {
        if (this.context instanceof AudioContext) {
          window.outputs.push([document.querySelector("#heard").textContent,
                               document.querySelector("#translated").textContent,
                               this.buffer.getChannelData(0).some(x=>Math.abs(x)>.01)])
        }
        return play.apply(this,args)
      }
    })
    // Keep the first response in flight when the next spoken phrase begins.
    let requests = 0
    await p.route(url+"/phrase", async route=>{
      if (++requests === 1) await new Promise(resolve=>setTimeout(resolve,1500))
      await route.continue()
    })
    await p.goto(url)
    await p.waitForSelector("#start:enabled")
    assert(await p.evaluate(()=>!window.trackStream && document.documentElement.scrollWidth<=innerWidth))
    await p.click("#start")
    await p.waitForFunction(()=>window.outputs.length>=2, null, {timeout:20000})
    assert.equal(requests,2)
    const outputs = await p.evaluate(()=>window.outputs)
    assert.match(outputs[0][0],/hello/i)
    assert.match(outputs[1][0],/weather/i)
    assert.notEqual(outputs[0][1],outputs[1][1])
    assert(outputs.every(([,text,sound])=>/\p{Script=Arabic}/u.test(text) && sound))
    await p.click("#start")
    assert(await p.evaluate(()=>window.trackStream.getTracks().every(t=>t.readyState==="ended")))
    await p.click("#swap")
    assert.equal(await p.inputValue("#src"),"ur")
    await p.evaluate(()=>{navigator.mediaDevices.getUserMedia=async()=>{throw new DOMException("Denied","NotAllowedError")}})
    await p.click("#start")
    await p.waitForFunction(()=>document.querySelector("#error").textContent.includes("Allow microphone"))
    assert.equal(await p.textContent("#start"),"Start microphone")
    console.log("Passed: two spoken phrases, distinct Urdu text and non-silent buffers, Stop, swap, permission denial.")
  } finally {
    await browser.close()
  }
}
check().catch(e=>{console.error(e);process.exitCode=1})
