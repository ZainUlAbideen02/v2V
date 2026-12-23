"use strict"
const details=document.querySelector("details")
const inventory=node("div","")
inventory.id="coverage"
const signalStatus=node("p","Prerecorded input · No device access · Audio withheld")
signalStatus.id="privacy"
$("feeds").before(signalStatus)
const revoke=node("button","Revoke & leave")
revoke.id="revoke"
revoke.onclick=()=>act("leave")
$("leave").after(revoke)
details.append(inventory)
const sessionStatus=node("p","")
sessionStatus.id="sessionStatus"
details.prepend(sessionStatus)
details.querySelector("summary").after(sessionStatus)
const alertText=node("p","")
alertText.setAttribute("role","status")
alertText.className="sr-only"
$("feeds").after(alertText)
let coverage=null
function updateResearch(){
 const {src,dst}=prefs()
 const feeds=Object.values(session?.feeds||{})
 const deferred=feeds.filter(f=>f.error).length
 const final=feeds.filter(f=>f.final&&f.target).length
 const status=deferred?"A translation was withheld. Retry or select captions only.":final?"Unreviewed final captions available.":""
 if(alertText.textContent!==status)alertText.textContent=status
 const note="Selected "+src+" → "+dst+" · automatic detection off · "+deferred+" deferred · "+(session?.state||"idle")
 if(sessionStatus.textContent!==note)sessionStatus.textContent=note
 if(!coverage)return
 const m=coverage.measured
 const label=k=>k?"development measured":"unmeasured"
 const text="Recognition "+label(m.asr.includes(src))+" · Translation "+
   (src===dst?"bypassed":label(m.mt.includes(src+"-"+dst)))+" · Generic speech "+label(m.tts.includes(dst))+
   ". No human clearance. Inventory indicates files, not verified quality."
 if(inventory.dataset.route!==text){
   inventory.dataset.route=text
   inventory.replaceChildren(node("p",text))
   for(const [name,stage] of Object.entries(coverage.stages)){
    const group=node("details","")
    group.append(node("summary",name.toUpperCase()+" · "+stage.local.length+" local / "+stage.declared.length+" listed"),
      node("p",stage.local.join(" · ")))
    inventory.append(group)
   }
 }
}
fetch("/inventory").then(r=>r.json()).then(data=>{coverage=data;updateResearch()})
 .catch(()=>{inventory.textContent="Inventory unavailable"})
new MutationObserver(updateResearch).observe($("feeds"),{childList:true})
for(const id of ["src","dst","text"])$(id).addEventListener("input",updateResearch)
new MutationObserver(updateResearch).observe($("status"),{childList:true})
