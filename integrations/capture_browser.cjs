// Deterministic 20 ms frame replay in muted Chrome. No platform audio devices.
// Fixture bytes and first transcripts travel only over the parent's pipes.
const {chromium} = require("playwright")
const {createInterface} = require("node:readline")
const assert = require("node:assert/strict")

async function main() {
  const url = process.argv[2]
  assert.match(url, /^http:\/\/127\.0\.0\.1:\d+$/)
  const browser = await chromium.launch({channel:"chrome",args:[
    "--disable-background-networking","--mute-audio","--use-fake-device-for-media-stream"
  ]})
  let external = 0
  try {
    const pages = []
    for await (const line of createInterface({input:process.stdin})) {
      const item = JSON.parse(line)
      if (item.scripts) {
        for (const script of item.scripts) {
          const page = await browser.newPage()
          await page.route("**/*", route=>{
            const path = route.request().url()
            if (!path.startsWith(url+"/")) { external++; return route.abort() }
            if (script && path===url+"/mic.js") return route.fulfill({body:script,contentType:"text/javascript"})
            return route.continue()
          })
          await page.goto(url)
          await page.waitForSelector("#start:enabled")
          pages.push(page)
        }
        console.log("true")
        continue
      }
      const result = []
      for (const page of pages) {
        result.push(await page.evaluate(async ({raw,rate,srcTag,dstTag,real,label,diagnose})=>{
          const samples = new Float32Array(Uint8Array.fromBase64(raw).buffer)
          const step = rate / 50
          src.value = srcTag
          src.onchange()
          dst.value = dstTag
          dst.onchange()
          voice.checked = !!label
          if (label && !$("voiceText").textContent.includes(label)) throw Error("Incorrect active voice")
          if (src.value!==srcTag || dst.value!==dstTag) throw Error("Route missing")
          const s = current = {abort:new AbortController(), frames:[],pending:[],count:0,
            floor:.0006,context:{sampleRate:rate}}
          const original = submit, originalPlay = play, rows = []
          if (label) play = async (_, data)=>{
            if ((data.voice || "eSpeak NG")!==label) throw Error("Wrong engine")
            const start = performance.now()
            const b = voiceBuffer(new OfflineAudioContext(1,1,22050),data)
            rows.at(-1).decode = performance.now()-start
            rows.at(-1).seconds = b.duration
            const request = performance.getEntriesByName(location.origin+"/phrase").at(-1)
            if (request) rows.at(-1).transfer = request.responseEnd-request.responseStart
            if (b.length*2!==atob(data.pcm).length || !b.length || b.sampleRate!==22050 || !b.getChannelData(0).some(x=>Math.abs(x)>.01))
              throw Error("Missing waveform")
            rows.at(-1).ready = performance.now()
            rows.at(-1).target = data.target
          }
          let pending, end
          submit = (session,frames)=>{
            if (frames.length>750 || frames.some(f=>f.some(x=>!Number.isFinite(x) || Math.abs(x)>1)))
              throw Error("Invalid segment duration or amplitude")
            const row = {start:end-frames.length,end}
            rows.push(row)
            if (real) {
              const t = performance.now()
              pending = original(session,frames).then(()=>{
                row.ms = performance.now()-t
                if (latest?.translator) row.translator = latest.translator
                if (latest?.recognizer) row.recognizer = latest.recognizer
                if (label) {
                  if (!row.ready && latest?.withheld && !latest.pcm && latest.target &&
                      $("error").textContent.includes("Audio withheld.") &&
                      $("translated").textContent === latest.target) {
                    row.withheld = latest.withheld
                    row.target = latest.target
                    return
                  }
                  if (!row.ready && diagnose && $("error").textContent && !latest?.pcm) {
                    row.failure = $("error").textContent
                    return
                  }
                  if (!row.ready) throw Error("Readback failed")
                  row.ready -= t
                }
                row.text = $("heard").textContent
                row.translated = !!$("translated").textContent
              })
            }
          }
          try {
            for (let i=0;i+step<=samples.length;i+=step) {
              end = i/step+1
              capture(s,samples.subarray(i,i+step))
              if (pending) { await pending; pending = null }
            }
            return rows
          } finally {
            play = originalPlay
            submit = original
            current = null
            clearResult()
          }
        },item))
      }
      assert.equal(external,0)
      console.log(JSON.stringify(result))
    }
  } finally {
    await browser.close()
  }
}
main().catch(e=>{console.error("Capture harness failed",e.name);process.exit(1)})
