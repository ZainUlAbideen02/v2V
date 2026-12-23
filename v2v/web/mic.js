"use strict"
const $ = id => document.getElementById(id)
const src = $("src"), dst = $("dst"), start = $("start"), voice = $("voice")
const statusLine = $("status"), error = $("error"), level = $("level")
let current = null, routes, voices, preferVoice = true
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
  $("voiceText").textContent = hasVoice ? "Speak translations aloud" : "Text only · No local voice for this language"
  $("translatedLabel").textContent = nameOf(dst.value) + " translation"
  start.textContent = busy ? "Stop microphone" : "Start microphone"
  start.classList.toggle("active", busy)
}
function reset() {
  $("heard").textContent = $("translated").textContent = error.textContent = ""
  statusLine.textContent = "Ready"
  controls()
}
src.onchange = () => { options(dst,routes[src.value],dst.value); reset() }
dst.onchange = reset
voice.onchange = () => { preferVoice = voice.checked }
$("swap").onclick = () => {
  const old = src.value
  src.value = dst.value
  options(dst,routes[src.value],old)
  reset()
}
fetch("/languages").then(r=>r.json()).then(data=>{
  routes = data.routes
  voices = data.voices
  options(src,Object.keys(routes),"en")
  options(dst,routes[src.value],"ur")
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
window.addEventListener("pagehide",()=>{ if (current) stop(current) })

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
async function play(s,data) {
  const bytes = Uint8Array.from(atob(data.pcm), c=>c.charCodeAt(0))
  const b = s.context.createBuffer(1,bytes.length/2,data.rate)
  b.copyToChannel(Float32Array.from(new Int16Array(bytes.buffer),x=>x/32768),0)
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
    $("heard").lang = src.value
    $("heard").textContent = data.source || ""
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
  const active = rms > Math.max(.003,s.floor*2.7)
  if (!s.talking) {
    s.frames.push(frame)
    if (s.frames.length > 15) s.frames.shift()
    if (!active) s.floor = .95*s.floor+.05*Math.min(rms,.01)
    s.count = active ? s.count+1 : 0
    if (!active && s.afterPhrase) {
      s.afterPhrase()
      s.afterPhrase = null
    }
    if (s.count < 3) return
    s.talking = true
    s.quiet = 0
    statusLine.textContent = "Hearing you…"
  } else {
    s.frames.push(frame)
    if (rms > Math.max(.002,s.floor*1.7)) { s.count++; s.quiet=0 }
    else s.quiet++
  }
  if (s.quiet >= 30 || s.frames.length >= 600) finishPhrase(s)
}
function finishPhrase(s) {
  const frames = s.frames
  const enough = s.count >= 6 && frames.length >= 11
  s.talking = false
  s.count = 0
  s.frames = []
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
