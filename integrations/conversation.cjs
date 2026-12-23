const {chromium}=require('playwright')
const assert=require('node:assert/strict')
;(async()=>{
 const url=process.argv[2]
 assert.match(url,/^http:\/\/127\.0\.0\.1:\d+$/)
 const browser=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
 try{
  const errors=[]
  async function tab(width){
   const p=await browser.newPage({viewport:{width,height:900},reducedMotion:"reduce"})
   p.setDefaultTimeout(45000)
   p.on("pageerror",e=>errors.push(e.name))
   await p.route("**/*",r=>r.request().url().startsWith(url+"/")?r.continue():r.abort())
   await p.addInitScript(()=>{
    window.mediaCalls=0
    navigator.mediaDevices.getUserMedia=()=>{mediaCalls++;throw Error()}
    window.AudioContext=class{constructor(){mediaCalls++;throw Error()}}
    HTMLMediaElement.prototype.play=()=>{mediaCalls++;throw Error()}
   })
   await p.goto(url)
   await p.waitForSelector("#run:enabled")
   assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
   await p.screenshot({path:"private/phase-18/replay-"+width+"-"+Date.now()+".png",fullPage:true})
   return p
  }
  const a=await tab(1200),b=await tab(390)
  assert.equal(await a.inputValue("#profile"),"tiny")
  await a.selectOption("#profile","small")
  await a.check("#retry")
  await a.focus("#run")
  await a.keyboard.press("Enter")
  await a.waitForFunction(()=>session?.state==="complete")
  assert(await a.evaluate(()=>Object.values(session.feeds).some(f=>f.profile==="small"&&f.verified&&!f.delivery)))
  await a.selectOption("#profile","tiny")
  await a.waitForFunction(()=>session.profile==="tiny"&&Object.keys(session.feeds).length===0)
  await a.click("#run")
  await a.waitForFunction(()=>session?.state==="complete")
  assert(await a.evaluate(()=>Object.values(session.feeds).some(f=>f.profile==="tiny"&&f.verified&&!f.delivery)))
  console.log("small and tiny inference verified")
  await a.click("#create")
  await a.waitForSelector("#code")
  await b.fill("#invite",await a.textContent("#code"))
  await b.click("#join")
  for(const p of [a,b]){
    await p.waitForSelector("#peers li:nth-child(2)")
    await p.locator("#room summary").click()
    await p.click("#arm")
    await p.waitForFunction(()=>document.querySelector("#testStatus").textContent.startsWith("Armed"))
  }
  for(const p of [a,b]){
    await p.click("#tone")
    await p.waitForFunction(()=>document.querySelector("#testStatus").textContent.startsWith("Sent"))
  }
  const signals=[]
  for(const p of [a,b]){
    await p.click("#analyze")
    await p.waitForFunction(()=>document.querySelector("#testStatus").textContent.startsWith("Received"))
    signals.push(await p.textContent("#testStatus"))
    assert.equal(await p.evaluate(()=>mediaCalls),0)
  }
  assert.deepEqual(signals.sort(),["Received 4800 samples · 1000 Hz · silent","Received 4800 samples · 600 Hz · silent"])
  console.log("AudioData both directions 4800 samples each, 600 and 1000 Hz")
  await a.click("#disarm")
  await a.waitForFunction(()=>!lease)
  await a.click("#run")
  await b.waitForFunction(()=>Object.values(session.feeds).some(f=>f.source))
  await a.selectOption("#profile","small")
  await b.waitForFunction(()=>!Object.keys(session.feeds).length)
  await a.click("#revoke")
  await b.waitForFunction(()=>session.peers.length===1)
  assert.deepEqual(errors,[])
  console.log("profile cancellation, revoke, no device access")
 }finally{await browser.close()}
})().catch(e=>{console.error(e.name,e.message.slice(0,240));process.exitCode=1})
