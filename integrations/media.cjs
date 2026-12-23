const {chromium}=require("playwright"), assert=require("node:assert/strict")
;(async()=>{
 const url=process.argv[2]
 assert.match(url,/^http:\/\/127\.0\.0\.1:\d+$/)
 const browser=await chromium.launch({channel:"chrome",args:["--disable-background-networking"]})
 try {
 const connect=async(room)=>{
   const p=await browser.newPage()
   await p.route("**/*",r=>r.request().url().startsWith(url+"/")?r.continue():r.abort())
   await p.addInitScript(()=>{
    window.devices=0
    navigator.mediaDevices.getUserMedia=()=>{devices++;throw Error()}
    window.post=async (path,args)=>{
     const r=await fetch(path,{method:"POST",headers:{"X-V2V":"local","Content-Type":"application/json"},body:JSON.stringify(args)})
     if(!r.ok)throw Error("denied")
     return await r.json()
    }
   })
   await p.goto(url)
   const id=await p.evaluate(async room=>{
     const [src,dst]=(await post("/control",{op:"info"})).default
     const s=await post("/control",{op:room?"join":"create",src,dst,room})
     window.key=s.key
     window.me=s.id
     window.lease=await post("/media",{key,op:"generated"})
     return {room:s.room,id:s.id}
   },room||"")
   return {p,...id}
 }
 const a=await connect(),b=await connect(a.room)
 async function send({p},peer){
   await p.evaluate(async peer=>{
    const args={peer,key,grant:lease.grant}
    const {channel}=await post("/media",{...args,op:"subscribe"})
    window.packet=(op,opt={})=>post("/media",{...args,channel,op,...opt})
    const samples=new Int16Array(960),period=me<peer?80:48
    for(let i=0;i<960;i++)samples[i]=i%period<period/2?4096:-4096
    const pcm=btoa(String.fromCharCode(...new Uint8Array(samples.buffer)))
    for(const seq of [0,2,1,4,5])await packet("send",{seq,pcm})
   },peer.id)
 }
 await Promise.all([send(a,b),send(b,a)])
 for(const {p,id} of [a,b]){
   const v=await p.evaluate(async()=>{
    let crossings=0,samples=0,lost=0,sequence=[]
    for(let i=0;i<5;i++){
     const result=await packet("receive",{flush:true})
     sequence.push(result.seq)
     const x=new Int16Array(Uint8Array.from(atob(result.pcm),s=>s.charCodeAt(0)).buffer)
     samples+=x.length
     for(let j=1;j<x.length;j++)if(x[j-1]>0&&x[j]<0)crossings++
     lost=result.lost
    }
    return {sequence,lost,samples,hz:crossings*48000/samples,devices}
   })
   assert.deepEqual(v,{sequence:[0,1,2,4,5],lost:1,samples:4800,hz:id===[a.id,b.id].sort()[0]?1000:600,devices:0})
   console.log(JSON.stringify(v))
 }
 await a.p.evaluate(()=>post("/media",{key,op:"revoke"}))
 await assert.rejects(b.p.evaluate(()=>packet("receive")),/denied/)
 for(const c of [a,b])await c.p.evaluate(()=>post("/control",{op:"leave",key}))
 }finally{await browser.close()}
})().catch(e=>{console.error(e.message);process.exitCode=1})
