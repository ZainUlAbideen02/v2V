"use strict"
const $ = id => document.getElementById(id)
const src = $("src"), dst = $("dst"), start = $("start"), voice = $("voice")
const statusLine = $("status"), error = $("error"), level = $("level")
let voiceLabels = {}
let current = null, routes, voices, preferVoice = true, preferredTarget = "ur"
const names = new Intl.DisplayNames(["en"], {type:"language"})
function nameOf(code) {
  try { return names.of(code) || code } catch { return code }
}
function options(select, codes, preferred) {
  select.replaceChildren(...codes.slice().sort((a,b)=>nameOf(a).localeCompare(nameOf(b)))
    .map(code => new Option(nameOf(code), code)))
  if (codes.includes(preferred)) select.value = preferred
}
function controls() {
  const busy = !!current
  src.disabled = dst.disabled = busy
  $("swap").disabled = busy || !routes[dst.value]?.includes(src.value) || src.value === dst.value
  const hasVoice = voices.includes(dst.value)
  voice.disabled = busy || !hasVoice
  voice.checked = hasVoice && preferVoice
  $("voiceText").textContent = hasVoice ? "Speak translations aloud · " + (voiceLabels[dst.value] || "eSpeak NG") : "Text only · No local voice for this language"
  $("translatedLabel").textContent = nameOf(dst.value) +
    (src.value!==dst.value ? " translation" : routes[src.value].length===1 ? " transcript · experimental" : " transcript")
  start.textContent = busy ? "Stop microphone" : "Start microphone"
  start.classList.toggle("active", busy)
}
let latest = null, checking = null
function clearResult() {
  checking?.abort()
  latest = checking = null
  $("check").hidden = $("meaning").hidden = true
  $("check").disabled = $("details").open = false
  for (const id of ["heard","translated","checking","back","kind","reason","caution",
                    "comparisonLabel","comparison","written","explainer","copyLabel"])
    $(id).textContent = ""
  $("sourceEdit").value = ""
  $("editStatus").textContent = ""
}
$("clear").onclick = clearResult
function showCheck(item, data) {
  const audio = !!data.heard, same = item.src === item.dst
  const language = nameOf(item.src)
  $("kind").textContent = audio ?
    (same || !data.back ? "Generated voice transcript" : "Voice translated back to " + language) :
    "Text check only" + (!same && data.back ? " · " + language : "")
  $("back").lang = item.src
  $("back").textContent = data.back
  $("back").hidden = !data.back
  $("reason").textContent = [data.reason, data.manual].filter(Boolean).join(" ")
  $("caution").textContent = data.flags.length ? "Possible changes — compare " + data.flags.join(", ") + "." : ""
  const label = audio ? "generated-voice transcript" : "written target text"
  $("comparisonLabel").textContent = nameOf(item.dst) + " · " + label
  $("comparison").lang = item.dst
  $("comparison").textContent = data.heard || item.target
  $("explainer").textContent = (same ? "Same language. No translation needed. " :
    data.back ? "This is the input to the reverse translation. " : "") +
    (audio ? "This checks the generated audio, not the speakers or what a listener understood." : "Audio was not verified.")
  $("difference").hidden = !audio || data.heard === item.target
  $("written").lang = item.dst
  $("written").textContent = $("difference").hidden ? "" : item.target
  $("copyLabel").textContent = "Copies the " + label + "."
  $("meaning").hidden = false
  $("check").hidden = true
}
$("check").onclick = async () => {
  if (!latest || checking) return
  const item = latest
  const controller = checking = new AbortController()
  $("check").disabled = true
  $("checking").textContent = "Checking locally…"
  const timer = setTimeout(()=>controller.abort(),30000)
  try {
    const response = await fetch("/check",{method:"POST",signal:controller.signal,
      headers:{"Content-Type":"application/json"},body:JSON.stringify(item)})
    const data = await response.json()
    if (latest !== item) return
    if (response.status === 429) {
      $("checking").textContent = "Busy translating. Check again shortly."
      return
    }
    if (!response.ok || data.id !== item.id) throw new Error()
    $("checking").textContent = ""
    showCheck(item,data)
  } catch {
    if (latest === item) $("checking").textContent = "Couldn’t check locally. Please try again."
  } finally {
    clearTimeout(timer)
    if (checking === controller) {
      checking = null
      $("check").disabled = false
    }
  }
}
$("copy").onclick = async () => {
  const item = latest
  if (!item || $("meaning").hidden) return
  try {
    await navigator.clipboard.writeText($("comparison").textContent)
    if (latest === item) $("copyLabel").textContent = "Copied · " + $("comparisonLabel").textContent
  } catch {
    if (latest === item) {
      $("copyLabel").textContent = "Select the text above to copy it manually."
      $("details").open = true
    }
  }
}
$("copyTranslation").onclick = async () => {
  if (!latest?.target) return
  try { await navigator.clipboard.writeText(latest.target); $("editStatus").textContent = "Translation copied." }
  catch { $("editStatus").textContent = "Select the translation and copy it manually." }
}
$("exportResult").onclick = () => {
  if (!latest) return
  const blob = new Blob([JSON.stringify({source: latest.source, translation: latest.target,
    source_language: latest.src, target_language: latest.dst}, null, 2)], {type:"application/json"})
  const link = document.createElement("a")
  link.href = URL.createObjectURL(blob); link.download = "v2v-translation.json"; link.click()
  URL.revokeObjectURL(link.href)
}
$("retranslate").onclick = async () => {
  const text = $("sourceEdit").value.trim()
  if (!text) { $("editStatus").textContent = "Enter source text first."; return }
  $("retranslate").disabled = true; $("editStatus").textContent = "Translating locally…"
  try {
    const response = await fetch("/text", {method:"POST", headers:{"Content-Type":"application/json"},
      body:JSON.stringify({source:text, src:src.value, dst:dst.value})})
    const data = await response.json()
    if (!response.ok || !data.target) throw new Error()
    latest = Object.freeze(data)
    $("heard").textContent = data.source; $("translated").textContent = data.target
    $("heard").lang = src.value; $("translated").lang = dst.value
    $("editStatus").textContent = data.warning || ("Translated with " + data.translator + ".")
    $("check").hidden = false
  } catch { $("editStatus").textContent = "Couldn’t translate edited text locally." }
  finally { $("retranslate").disabled = false }
}
$("saveCorrection").onclick = () => {
  if (!latest || !$("sourceEdit").value.trim()) { $("editStatus").textContent = "Translate or edit a result first."; return }
  const corrections = JSON.parse(localStorage.getItem("v2v-corrections") || "[]")
  corrections.push({source:$("sourceEdit").value.trim(), translation:latest.target,
    src:src.value, dst:dst.value, saved_at:new Date().toISOString()})
  localStorage.setItem("v2v-corrections", JSON.stringify(corrections.slice(-100)))
  $("editStatus").textContent = "Saved locally on this browser only."
}
function reset() {
  clearResult()
  error.textContent = ""
  statusLine.textContent = "Ready"
  controls()
}
src.onchange = () => { options(dst,routes[src.value],preferredTarget); reset() }
dst.onchange = () => { preferredTarget = dst.value; reset() }
voice.onchange = () => { preferVoice = voice.checked }
$("swap").onclick = () => {
  const old = src.value
  src.value = dst.value
  preferredTarget = old
  options(dst,routes[src.value],preferredTarget)
  reset()
}
fetch("/languages").then(r=>r.json()).then(data=>{
  routes = data.routes
  voices = data.voices
  voiceLabels = data.voiceLabels || {}
  options(src,Object.keys(routes),"en")
  for (const option of src.options)
    if (routes[option.value].length === 1) option.text += " · transcription only"
  options(dst,routes[src.value],preferredTarget)
  reset()
  start.disabled = false
}).catch(()=>{ statusLine.textContent = "Local models unavailable. Restart V2V." })

function stop(s, message="Microphone off") {
  if (current !== s) return
  current = null
  s.abort.abort()
  s.pending.length = 0
  s.frames.length = 0
  s.afterPhrase?.()
  if (s.node) s.node.port.onmessage = null
  s.stream?.getTracks().forEach(t=>t.stop())
  s.context?.close().catch(()=>{})
  level.value = 0
  statusLine.textContent = message
  controls()
}
window.addEventListener("pagehide",()=>{ if (current) stop(current); clearResult() })

async function pcm16(frames,rate) {
  const length = frames.reduce((n,f)=>n+f.length,0)
  const renderer = new OfflineAudioContext(1,Math.round(length*16000/rate),16000)
  const b = renderer.createBuffer(1,length,rate)
  let i = 0
  for (const f of frames) { b.copyToChannel(f,0,i); i+=f.length }
  const input = renderer.createBufferSource()
  input.buffer = b
  input.connect(renderer.destination)
  input.start()
  const out = await renderer.startRendering()
  return Int16Array.from(out.getChannelData(0),x=>Math.max(-32768,Math.min(32767,Math.round(x*32768))))
}
function voiceBuffer(context, data) {
  const bytes = Uint8Array.fromBase64 ? Uint8Array.fromBase64(data.pcm) :
    Uint8Array.from(atob(data.pcm), c=>c.charCodeAt(0))
  const input = new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength)
  const b = context.createBuffer(1,bytes.length/2,data.rate)
  const channel = b.getChannelData(0)
  for (let i=0; i<channel.length; i++) channel[i] = input.getInt16(i*2,true)/32768
  return b
}
async function play(s,data) {
  const b = voiceBuffer(s.context,data)
  const output = s.context.createBufferSource()
  output.buffer = b
  output.connect(s.context.destination)
  await new Promise(resolve=>{
    s.abort.signal.addEventListener("abort",resolve,{once:true})
    output.start()
    output.onended = () => {
      s.abort.signal.removeEventListener("abort",resolve)
      resolve()
    }
  })
}
async function submit(s,frames) {
  if (current !== s) return
  s.busy = true
  error.textContent = ""
  level.value = 0
  statusLine.textContent = "Translating · Still listening"
  const timeout = setTimeout(()=>stop(s,"Translation timed out. Try again."),30000)
  try {
    const body = await pcm16(frames,s.context.sampleRate)
    if (current !== s) return
    const res = await fetch("/phrase",{method:"POST",body,signal:s.abort.signal,
      headers:{"Content-Type":"application/octet-stream","X-Source":src.value,
               "X-Target":dst.value,"X-Speak":voice.checked?"1":"0"}})
    const data = await res.json()
    clearTimeout(timeout)
    if (current !== s) return
    clearResult()
    if (res.ok && data.target && data.src === src.value && data.dst === dst.value) {
      latest = Object.freeze(data)
      $("check").hidden = false
    }
    $("heard").lang = src.value
    $("heard").textContent = data.source || ""
    $("sourceEdit").value = data.source || ""
    $("translated").lang = dst.value
    $("translated").textContent = data.target || ""
    if (data.error || !res.ok) error.textContent = data.error || "Translation failed."
    if (data.warning) error.textContent = data.warning
    if (voice.checked && data.pcm) {
      // Do not interrupt a new phrase that began during inference.
      if (s.talking || s.count) await new Promise(resolve=>{ s.afterPhrase = resolve })
      if (current !== s) return
      s.speaking = true
      s.frames.length = 0
      s.recent = []
      s.strong = 0
      level.value = 0
      statusLine.textContent = "Speaking…"
      await play(s,data)
      await new Promise(resolve=>setTimeout(resolve,250))
    }
  } catch {
    if (current === s) error.textContent = "Couldn’t finish the translation. Check the local server and try again."
  } finally {
    clearTimeout(timeout)
    if (current === s) {
      s.busy = false
      s.speaking = false
      if (s.pending.length) submit(s,s.pending.shift())
      else statusLine.textContent = s.talking ? "Hearing you…" : "Listening…"
    }
  }
}
function capture(s,frame) {
  if (current !== s || s.speaking) return
  const rms = Math.sqrt(frame.reduce((v,x)=>v+x*x,0)/frame.length)
  level.value = Math.min(1,rms*16)
  const strong = rms > Math.max(.003,s.floor*2.7)
  const active = rms > Math.max(.00028,s.floor*2.7)
  const sustained = rms > Math.max(.00018,s.floor*1.7)
  const voiced = sustained && hasPeriod(frame)
  s.frames.push(frame)
  if (!s.talking) {
    // Preserve the ordinary three-frame onset. A softer onset needs several
    // frames of changing, periodic sound within the same 300 ms pre-roll.
    // Keep the original pre-roll alignment during the extra evidence wait.
    // Otherwise even one shifted frame can change a normal ASR result.
    if (s.frames.length > 22) s.frames.shift()
    if (!active || !voiced)
      s.floor = .95*s.floor+.05*Math.min(rms,.01)
    s.strong = strong ? (s.strong || 0)+1 : 0
    s.recent ??= []
    s.recent.push({rms,active,voiced})
    if (s.recent.length > 10) s.recent.shift()
    const hits = s.recent.filter(f=>f.active)
    const levels = hits.map(f=>f.rms)
    const periods = hits.filter(f=>f.voiced).length
    // A steady fan can be periodic too. Learn it as background so that
    // it cannot hold a pending readback open indefinitely.
    if (hits.length===10 && Math.max(...levels)<1.4*Math.min(...levels)) {
      s.floor = Math.min(rms,.01)
      s.recent = []
      s.strong = 0
    }
    s.count = active && s.recent.length ? hits.length : 0
    if (!s.count && s.afterPhrase) {
      s.afterPhrase()
      s.afterPhrase = null
    }
    if (!s.count || (s.strong<3 && (hits.length<4 || periods<2)) ||
        Math.max(...levels)<1.4*Math.min(...levels)) return
    s.frames = s.frames.slice(-15-Math.max(0,s.strong-3))
    s.talking = true
    s.quiet = 0
    s.periods = periods
    s.low = Math.min(...levels)
    s.high = Math.max(...levels)
    s.recent = []
    s.strong = 0
    statusLine.textContent = "Hearing you…"
  } else {
    if (sustained) {
      s.count++
      s.low = Math.min(s.low,rms)
      s.high = Math.max(s.high,rms)
      if (voiced) s.periods++
    }
    if (rms > Math.max(.002,s.floor*1.7) || (sustained && (voiced || s.high<.006))) s.quiet=0
    else s.quiet++
  }
  // Prefer a natural gap after 12 s. Never overlap or discard the next frame.
  if (s.quiet >= 30 || (s.frames.length>=600 && s.quiet>=10) || s.frames.length>=749)
    finishPhrase(s)
}
function hasPeriod(frame) {
  // Normalized autocorrelation over a 20 ms frame, sampled at about 8 kHz.
  // A click or broadband noise rarely repeats at a speech pitch lag.
  const step = Math.max(1, Math.round(frame.length/160))
  for (let lag=Math.round(frame.length/9); lag<=frame.length*.6; lag+=step) {
    let xy=0, xx=0, yy=0
    for (let i=lag;i<frame.length;i+=step) {
      const x=frame[i], y=frame[i-lag]
      xy+=x*y
      xx+=x*x
      yy+=y*y
    }
    if (xy>0 && xy*xy>.30*xx*yy) return true
  }
  return false
}
// A whole-phrase gain cannot recover a quiet correction beside loud speech.
// Only lift sustained soft, voiced passages separated from loud frames.
// Peaks bound the ramp at both ends of each frame, with at most 24 dB gain.
function balance(frames) {
  const peaks = frames.map(f=>f.reduce((m,x)=>Math.max(m,Math.abs(x)),0))
  if (Math.max(...peaks)<.12) return
  for (let i=0; i<frames.length;) {
    if (peaks[i]>=.02) { i++; continue }
    const start = i
    let voiced = 0
    while (i<frames.length && peaks[i]<.02) {
      if (peaks[i]>.001 && hasPeriod(frames[i])) voiced++
      i++
    }
    if (voiced<8) continue
    const gain = Math.min(16,.12/Math.max(...peaks.slice(start,i)))
    for (let j=start;j<i;j++) {
      const frame = frames[j]
      for (let k=0;k<frame.length;k++) {
        const position = j+k/frame.length
        frame[k] *= 1+(gain-1)*Math.min(1,(position-start)/3,(i-position)/3)
      }
    }
  }
}
function finishPhrase(s) {
  const frames = s.frames
  const enough = s.count >= 6 && frames.length >= 11 && s.periods>=2 && s.high>1.4*s.low
  s.talking = false
  s.count = 0
  s.frames = []
  if (enough) balance(frames)
  if (enough && s.busy) {
    if (s.pending.length >= 2) {
      stop(s,"Microphone off")
      error.textContent = "Too much speech queued. Please restart and repeat the last phrases."
      return
    }
    s.pending.push(frames)
  } else if (enough) submit(s,frames)
  s.afterPhrase?.()
  s.afterPhrase = null
  statusLine.textContent = s.busy ? "Translating · Still listening" : "Listening…"
}
async function listen() {
  const s = {abort:new AbortController(),frames:[],pending:[],count:0,floor:.0006}
  current = s
  reset()
  statusLine.textContent = "Allow microphone access…"
  try {
    if (!navigator.mediaDevices?.getUserMedia || !window.AudioWorkletNode)
      throw new Error("browser")
    s.context = new AudioContext()
    await s.context.resume()
    if (current !== s) return
    const stream = await navigator.mediaDevices.getUserMedia({audio:{
      channelCount:1, echoCancellation:true, noiseSuppression:true, autoGainControl:true
    }})
    if (current !== s) { stream.getTracks().forEach(t=>t.stop()); return }
    s.stream = stream
    stream.getAudioTracks()[0].onended = ()=>stop(s,"Microphone disconnected")
    await s.context.audioWorklet.addModule("/frames.js")
    if (current !== s) return
    s.node = new AudioWorkletNode(s.context,"frames")
    s.input = s.context.createMediaStreamSource(stream)
    s.node.port.onmessage = e=>capture(s,e.data)
    s.input.connect(s.node)
    s.node.connect(s.context.destination)
    statusLine.textContent = "Listening…"
  } catch (e) {
    if (current !== s) return
    stop(s)
    error.textContent = e.name==="NotAllowedError" ?
      "Allow microphone access in this browser and in Mac System Settings → Privacy & Security → Microphone." :
      e.name==="NotFoundError" ? "No microphone found. Connect one and try again." :
      "Couldn’t start the microphone. Open the local link directly in Chrome or Safari and check the input device."
  }
}
start.onclick = () => current ? stop(current) : listen()
