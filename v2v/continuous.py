"""Paced shadow segmentation over stitched development audio. Never deliver it."""
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from queue import Queue
import numpy as np
from .cascade import Stack, Causal, clips, signal, routes, paced, millis, release
from .audit_runs import ROOT, require, atomic, encode, stats
from .voice import RATE

def exercise(stack,src,dst,x,window):
    clock=millis()
    now=lambda:millis()-clock
    r=Causal(stack.asr,"continuous",src,2,window=window)
    q=dict(drops=0,late_frames=0,backlog_ms=0,high_water=0)
    trace=[]
    futures=[]
    stop=Event()

    def render(e,arrival):
        text=e["text"]
        item=dict(id=e["span"],end=e["source_end"],arrival=arrival,start=now(),delivery=False)
        if e["conflict"] or not text:
            return dict(item,error="unstable")
        try:
            value=stack.mt(text,src,dst)
            item.update(mt=now(),target=value,reason=release(text,value,src,dst)["reason"])
            total=0
            audible=False
            packets=[]
            for pcm,stamp,active in stack.voice.chunks(dst,value,stop):
                y=np.frombuffer(pcm,"<i2").astype(int)
                packets.append((total,len(y),stamp-clock,active))
                total+=len(y)
                audible=audible or bool(np.any(abs(y)>=328))
                if total>=RATE*.08 and audible and "playable" not in item:
                    item["playable"]=stamp-clock
            return dict(item,packets=packets,samples=total,done=now())
        except (RuntimeError,ValueError):
            return dict(item,error="generation")
    with ThreadPoolExecutor(1) as pool:
        def collect(events):
            for e in events:
                if not e["kind"].startswith("asr"):
                    continue
                trace.append(e)
                if e["kind"]=="asr_final":
                    if sum(not f.done() for f in futures)>=3:
                        raise BufferError("translation queue full")
                    futures.append(pool.submit(render,e,now()))
        for frame,offset in paced(x,16000,q):
            collect(r.push(frame,offset))
        end=now()
        collect(r.flush())
        renders=[f.result(timeout=60) for f in futures]
    return dict(src=src,dst=dst,window=window,frames=len(x),queue=q,end=end,elapsed=now(),
                asr=trace,results=renders)

def analyze(rows):
    require(len(rows)==2)
    result=[]
    for row in rows:
        require(row["end"]>=row["frames"]/16-.5 and not row["queue"]["drops"])
        ids=[e["span"] for e in row["asr"] if e["kind"]=="asr_final"]
        require(ids and ids==[e["id"] for e in row["results"]] and len(set(ids))==len(ids))
        plays=[]
        tail=0
        for e in row["results"]:
            require(not e["delivery"] and e["arrival"]<=e["start"])
            if "error" in e:
                continue
            offset=0
            last=e["mt"]
            require(e["start"]<=last)
            for start,n,t,active in e["packets"]:
                require(start==offset and n>0 and last<=t<=e["done"] and active>=0)
                offset+=n
                last=t
            require(offset==e["samples"] and offset>0)
            if "playable" in e:
                plays.append(e["playable"])
                tail=max(tail,e["playable"])+offset*1000/RATE
        result.append(dict(window=row["window"],end=row["end"],segments=len(ids),
            partials=sum(e["kind"]=="asr_partial" and bool(e["text"]) and e["ms"]<row["end"] for e in row["asr"]),
            conflicts=sum(e["conflict"] for e in row["asr"]),first=min(plays) if plays else None,
            before_end=sum(t<row["end"] for t in plays),failed=len(ids)-len(plays),
            backlog=row["queue"]["backlog_ms"],virtual_lag=max(0,tail-row["end"])))
    return result

def run(stack):
    src,dst=routes(stack.reg)[0]
    x=np.concatenate([signal(c) for c in clips() if c["language"]==src][:4])
    rows=[exercise(stack,src,dst,x,window) for window in (6,24)]
    atomic(ROOT/"continuous.json",encode(rows))
    return analyze(rows)

if __name__=="__main__":
    stack=Stack()
    try:
        print(run(stack))
    finally:
        stack.close()
