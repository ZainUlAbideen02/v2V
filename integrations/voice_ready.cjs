const {chromium} = require("playwright")
const assert = require("node:assert/strict")
const fixtures = JSON.parse(require("node:fs").readFileSync(0,"utf8"))

async function measure() {
  const browser = await chromium.launch({channel:"chrome",args:[
    "--disable-background-networking","--mute-audio","--use-fake-device-for-media-stream"
  ]})
  try {
    const pages = []
    for (const port of process.argv.slice(2)) {
      assert.match(port,/^\d+$/)
      const url = "http://127.0.0.1:"+port
      const p = await browser.newPage()
      await p.route("**/*",r=>r.request().url().startsWith(url+"/") ? r.continue() : r.abort())
      await p.goto(url)
      await p.waitForSelector("#start:enabled")
      pages.push(p)
    }
    const times = [[],[]]
    for (const [i,fixture] of fixtures.entries()) {
      const outputs = []
      for (const j of (i%2 ? [1,0] : [0,1])) {
        const result = await pages[j].evaluate(async ([src,dst,raw])=>{
          const body = Uint8Array.fromBase64(raw)
          const context = new OfflineAudioContext(1,1,22050)
          const start = performance.now()
          const res = await fetch("/phrase",{method:"POST",body,headers:{
            "Content-Type":"application/octet-stream","X-Source":src,"X-Target":dst,"X-Speak":"1"}})
          const data = await res.json()
          const b = voiceBuffer(context,data)
          const ms = performance.now()-start
          if (!b.length || b.sampleRate!==22050) throw Error("invalid audio")
          return {ms,voice:!!data.voice,target:data.target}
        },fixture)
        assert.equal(result.voice,!!j)
        times[j].push(result.ms)
        outputs.push(result.target)
      }
      assert(outputs[0] && outputs[0]===outputs[1])
    }
    console.log("Paired readiness ms (baseline, native)",JSON.stringify(times))
  } finally { await browser.close() }
}
measure().catch(()=>{console.error("Readiness check failed");process.exitCode=1})
