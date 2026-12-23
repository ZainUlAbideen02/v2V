"use strict"
const $=id=>document.getElementById(id)
const label=new Intl.DisplayNames(["en"],{type:"language"})
const names=new Map()
let session=null,info,busy=false,last=""
function node(tag,text,lang){
  const n=document.createElement(tag)
  n.textContent=text
  if(lang){n.lang=lang;n.dir="auto"}
  return n
}
function prefs(){
  const v=$("dst").value.trim()
  return {src:$("src").value,dst:names.get(v)||v,text:$("text").checked}
}
function route(){
  const {src,dst,text}=prefs()
  $("route").textContent=!info?.targets.includes(dst)?"Choose a listed target":src+" → "+dst+
    (src===dst?" · Same language":" · Direct")+(text?" · Text only":info.voices.includes(dst)?" · Local voice":" · Voice unavailable")
}
async function api(op,args={}){
  const res=await fetch("/control",{method:"POST",headers:{"X-V2V":"local","Content-Type":"application/json"},
    body:JSON.stringify({op,...args}),signal:AbortSignal.timeout(6000)})
  const data=await res.json()
  if(!res.ok)throw Error(data.error||"Request refused")
  return data
}
function draw(){
  const s=session,room=s&&!s.solo
  $("room").hidden=!room
  $("lobby").hidden=!!room
  for(const id of ["change","clear","stop"])$(id).hidden=!s
  $("run").textContent=room?"Send local clip":"Run local demo"
  $("run").disabled=!info||!!s?.muted||s?.state==="running"
  $("status").textContent=s?.muted?"Muted":s?.state||"Ready"
  if(room){
    $("code").textContent=s.room
    $("mute").textContent=s.muted?"Unmute input":"Mute input"
    $("peers").replaceChildren(...s.peers.map(p=>node("li",(p.id===s.id?"You":p.id)+" · "+p.src+" → "+p.dst+" · "+(p.muted?"muted":p.state))))
  }else{$("code").textContent="";$("peers").replaceChildren()}
  const entries=Object.entries(s?.feeds||{})
  if(!entries.length)entries.push(["",{}])
  const snapshot=JSON.stringify(entries)
  if(last===snapshot)return
  last=snapshot
  $("feeds").replaceChildren(...entries.map(([id,f])=>{
    const box=node("article","")
    const original=node("p",f.source||"Original captions will appear here.",f.src)
    if(f.source&&f.stable&&f.source.startsWith(f.stable)){
      original.replaceChildren(node("span",f.stable),node("i",f.source.slice(f.stable.length)))
    }else if(f.source)original.replaceChildren(node("i",f.source))
    box.append(node("small",(room?id+" · ":"")+(f.conflict?"REVISED":f.stage||"WAITING").toUpperCase()),original,
      node("small",f.final?"MODEL FINAL · UNREVIEWED":"TENTATIVE TRANSLATION"),
      node("p",f.target||(f.error?"Translation deferred · "+f.error:"Waiting for translation…"),f.dst))
    if(f.error)box.append(node("strong","Deferred · "+f.error))
    if(f.playable)box.append(node("strong","Playable at "+(f.playable/1000).toFixed(2)+" s · "+(f.early?"before":"after")+" input ended"))
    return box
  }))
  $("info").textContent=entries.map(([id,f])=>id+" "+(f.ms||0)+" ms · "+(f.samples||0)+" frames · estimated drain "+(f.drain||0)+" ms · capture backlog "+(f.backlog??"pending")+" ms").join(" / ")
}
async function act(op){
  if(busy){
    if(op!=="poll")setTimeout(()=>act(op),50)
    return
  }
  busy=true
  try{
    if(op!=="poll")$("error").textContent=""
    if(op==="create"||op==="join"){
      if(session){await api("leave",{key:session.key});session=null;draw()}
      session=await api(op,{...prefs(),room:$("invite").value.trim()})
      $("invite").value=""
    }else{
      if(op==="start"){
        if(!session)session=await api("solo",prefs())
        else {
          const me=session.peers.find(p=>p.id===session.id)
          if(me.src!==prefs().src||me.dst!==prefs().dst||me.text!==prefs().text||session.solo)
            session=await api("change",{key:session.key,...prefs()})
        }
      }
      const data=await api(op,{key:session.key,...(op==="change"?prefs():{})})
      session=op==="leave"?null:data
    }
    draw()
  }catch(e){
    $("error").textContent=e.message
    if(op==="poll"){session=null;draw();$("status").textContent="Disconnected"}
  }finally{busy=false}
}
for(const op of ["run","change","stop","clear","join","create","leave","mute","reconnect"])
  $(op).onclick=()=>act(op==="run"?"start":op)
for(const id of ["src","dst","text"])$(id).oninput=route
$("dst").onfocus=()=>$("dst").select()
api("info").then(data=>{
  info=data
  const display=k=>{
    const native=new Intl.DisplayNames([k],{type:"language"}).of(k)
    return label.of(k)+(native===label.of(k)?"":" · "+native)+" ("+k+")"
  }
  for(const k of info.sources)$("src").add(new Option(display(k),k))
  for(const k of info.targets){names.set(display(k),k);$("languages").append(new Option("",display(k)))}
  $("src").value=info.default[0]
  $("dst").value=display(info.default[1])
  $("ready").textContent="Models ready · Local CPU"
  route();draw()
  setInterval(()=>{if(session)act("poll")},300)
}).catch(()=>{$("error").textContent="Could not load local engines. Restart the server and reload."})

window.addEventListener("pagehide",()=>{
  if(session)fetch("/control",{method:"POST",keepalive:true,headers:{"X-V2V":"local"},
    body:JSON.stringify({op:"leave",key:session.key})}).catch(()=>{})
})
