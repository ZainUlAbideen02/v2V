"use strict"
// The server supplies the verified inventory. No media graph or local storage.
const settings=document.createElement("fieldset")
settings.innerHTML=`<legend>Replay settings</legend>
<label>Recognition <select id="profile" disabled></select></label>
<label>Recording <select id="sample"></select></label>
<label><input type="checkbox" id="retry"> Retry capped translations once</label>
<label><input type="checkbox" id="detector"> Quiet input experiment</label>
<p id="loaded" role="status"></p>`
document.querySelector(".controls").append(settings)
const stages=document.createElement("details")
stages.append(node("summary","Supervised conversation · locked"))
details.after(stages)
const normalPrefs=prefs
const originalDraw=draw
const originalAct=act
let catalog=null
function samples(){
 const count=catalog.counts[$("src").value]||0
 $("sample").replaceChildren(...Array.from({length:count},(_,i)=>new Option(
     String(i+1)+(i===0?" · shortest":i===count-1?" · longest":""),String(i))))
}
prefs=()=>({...normalPrefs(),profile:$("profile").value,retry:$("retry").checked,
            sample:$("sample").value,detector:$("detector").checked})
function configStatus(){
 const s=prefs()
 const selected=s.profile==="small"?"Small":"Tiny"
 const assessed=catalog&&[s.src,s.dst].every(tag=>catalog.timingHints.includes(tag))
 const message=catalog?"Selected "+selected+" · Loaded "+catalog.profiles.join(" and ")+
    (catalog.profiles.includes("small")?"":" · Small unavailable, check local weights")+
    " · No automatic fallback · "+(assessed?"Experimental timing cues":"Timing risk unassessed"):"Checking installed profiles…"
 if($("loaded").textContent!==message)$("loaded").textContent=message
}
draw=()=>{
 originalDraw()
 if(session&&!session.solo){
   if(!lab.isConnected)$("room").append(lab)
 }else lab.remove()
 if(!catalog)$("run").disabled=true
 configStatus()
 for(const item of session?.preflight||[]){
   const el=stages.querySelector('[data-stage="'+item.purpose+'"]')
   const summary=item.purpose+" · "+item.granted+"/"+item.required+" grants · locked"
   if(el&&el.textContent!==summary)el.textContent=summary
 }
 const views=Object.values(session?.feeds||{})
 const cards=$("feeds").querySelectorAll("article")
 views.forEach((f,i)=>{
  if(!cards[i])return
  let note=cards[i].querySelector(".receipt")
  if(!note){note=node("p","");note.className="receipt";cards[i].append(note)}
  const reason={critical:"Correction or sensitive term",unassessed:"Language risk unassessed",
    backlog:"Audio queue full",conflict:"Earlier candidate contradicted",context:"Waiting for more context",
    retracted:"Recognition revised",unsupported:"Route unavailable",agreement:"Matching revisions",stable_clause:"Stable source clause · translation unreviewed",
    pause:"Stable through a pause"}[f.reason]||"Waiting for evidence"
  const failure={generation_loop:"Repeated translation withheld",cap:"Translation reached its length limit",
     overload:"Input arrived faster than the queue could process it",render_failed:"No verified audio received",
     no_speech:"No speech detected",inference_failed:"Local engine stopped"}[f.error]
  const receipt=f.verified?(f.candidate?"Candidate buffer":"Final diagnostic buffer")+
      " · "+f.samples+" samples checked"+(f.early?" · before scheduled end":""):"No verified buffer yet"
  const text=f.src+" → "+f.dst+" · "+(f.profile||"Starting")+" · "+(failure||reason)+" · "+receipt+
      (f.retried?" · retried":"")+(f.coalesced?" · "+f.coalesced+" tentative updates skipped":"")+" · Audio withheld"
  if(note.textContent!==text)note.textContent=text
 })
}
act=async op=>{
 if(!catalog&&op!=="leave")return
 if(op==="start"&&session&&!session.solo){
  const p=prefs()
  if(["profile","sample","detector","retry"].some(k=>p[k]!==session[k])){
   $("error").textContent="Apply your replay settings before sending."
   return
  }
 }
 await originalAct(op)
}
$("src").addEventListener("input",()=>{if(catalog)samples();configStatus()})
$("dst").addEventListener("input",configStatus)
for(const id of ["profile","sample","detector","retry"]){
 $(id).onchange=()=>{
   configStatus()
   if(session)act("change")
 }
}
fetch("/inventory").then(r=>r.json()).then(data=>{
 catalog=data
 for(const k of catalog.profiles)$("profile").add(new Option("Whisper "+(k==="small"?"Small":"Tiny"),k))
 $("profile").value=catalog.defaultProfile
 $("profile").disabled=false
 for(const [purpose,why] of Object.entries(catalog.supervised)){
   const headline=node("strong",purpose+" · locked")
   headline.dataset.stage=purpose
   stages.append(headline,node("p",why))
 }
 stages.append(node("p","No device permissions, recording or active grants. Stop clears pending work. Revoke & leave closes your session."))
 function ready(){
   if(!info)return
   samples()
   draw()
 }
 if(info)ready()
 else new MutationObserver((_,o)=>{if(info){o.disconnect();ready()}}).observe($("src"),{childList:true})
}).catch(()=>{$("error").textContent="Profile inventory unavailable. Restart the local server."})

// Only the two backend-validated generated waveforms can traverse /media.
// A browser AudioData consumer decodes into memory without an AudioContext.
const lab=document.createElement("details")
lab.innerHTML=`<summary>Generated media rehearsal</summary>
 <p>Two tabs only. Arm both, send from each, then inspect the other signal. Leases expire after one minute. No speakers or microphone.</p>
 <div class="row"><button id="arm">Arm generated test</button><button id="tone">Send test signal</button>
 <button id="analyze">Analyze incoming</button><button id="disarm">Revoke test</button></div>
 <p role="status" id="testStatus">Off</p>`
let lease=null
const resetTest=()=>{
 lease=null
 lab.querySelector("#testStatus").textContent="Off"
}
async function media(op,data={}){
 const res=await fetch("/media",{method:"POST",headers:{"X-V2V":"local","Content-Type":"application/json"},
     body:JSON.stringify({key:session.key,op,...data}),signal:AbortSignal.timeout(4000)})
 if(!res.ok)throw Error()
 return res.json()
}
function unpack(bytes,seq){
 if(typeof AudioData==="undefined")throw Error()
 const block=new AudioData({format:"s16",sampleRate:48000,numberOfFrames:960,numberOfChannels:1,
                             timestamp:seq*20000,data:bytes})
 try{
   if(block.numberOfFrames!==960||block.timestamp!==seq*20000)throw Error()
   const samples=new Int16Array(960)
   block.copyTo(samples,{planeIndex:0,format:"s16"})
   return samples
 }finally{block.close()}
}
async function testMedia(action){
 const s=session
 try{
  if(action==="disarm"){
   resetTest()
   await media("revoke")
   return
  }
  if(!s||s.muted||s.peers.length!==2||typeof AudioData==="undefined")throw Error()
  if(action==="arm"){
   const grant=await media("generated")
   if(s.key!==session?.key||s.epoch!==session.epoch)return
   lease={...grant,key:s.key,expires:performance.now()+60000}
   lab.querySelector("#testStatus").textContent="Armed · synthetic only"
   return
  }
  const current=lease
  const valid=()=>current&&current===lease&&current.key===session?.key&&current.generation===session.epoch&&performance.now()<current.expires
  if(!valid())throw Error()
  const peer=s.peers.find(p=>p.id!==s.id).id
  const args={peer,grant:current.grant}
  const {channel}=await media("subscribe",args)
  const period=s.id<peer?80:48
  let cycles=0
  for(let seq=0;seq<5;seq++){
   if(!valid())throw Error()
   if(action==="tone"){
    const x=Int16Array.from({length:960},(_,i)=>i%period<period/2?4096:-4096)
    const pcm=btoa(String.fromCharCode(...new Uint8Array(unpack(x,seq).buffer)))
    await media("send",{...args,channel,seq,pcm})
   }else{
    const packet=await media("receive",{...args,channel,flush:true})
    if(packet.lost||packet.seq!==seq||!valid())throw Error()
    const x=unpack(Uint8Array.from(atob(packet.pcm),c=>c.charCodeAt(0)),seq)
    for(let j=1;j<x.length;j++)if(x[j-1]>0&&x[j]<0)cycles++
   }
  }
  if(valid())lab.querySelector("#testStatus").textContent=action==="tone"?"Sent 4800 synthetic samples":
       "Received 4800 samples · "+cycles*10+" Hz · silent"
 }catch{
   resetTest()
   if(session?.key===s?.key&&session)await media("revoke").catch(()=>{})
   lab.querySelector("#testStatus").textContent="Test unavailable. Use two unmuted tabs with AudioData support and rearm both."
 }
}
for(const id of ["arm","tone","analyze","disarm"])lab.querySelector("#"+id).onclick=()=>testMedia(id)
new MutationObserver(()=>{
 if(lease&&(lease.key!==session?.key||lease.generation!==session.epoch||performance.now()>=lease.expires))resetTest()
}).observe($("status"),{childList:true})
