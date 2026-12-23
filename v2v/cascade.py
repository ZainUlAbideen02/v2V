"""Causal development replay. No delivery adapter or reference inputs."""
import argparse, json, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from .live import dev,signal
from .measure import millis
from .asr import Recognition,paced
from .audio import frames
from .mt import Translator,risky
from .whisper import Whisper
from .voice import Engine,RATE
from .acquire import atomic,encode

class Causal(Recognition):
    def decode(self, final=False):
        e,=super().decode(final)
        e["conflict"]=e["reason"]=="stable_conflict"
        if e["conflict"]:
            self.fixed=""
            e.update(stable_text="",stable=0,rollback=True)
        return [e]

def release(source:str,target:str,a:str,b:str)->dict:
    reason="review_required"
    if not target.strip():
        reason="empty"
    elif risky(source,a) or risky(target,b):
        reason="critical_or_unassessed"
    return dict(delivery=False,reason=reason)

class CheckedModel:
    """Keep the legacy caps and split the old combined error."""
    def __init__(self,model):
        self.model=model
    def translate_batch(self,*args,**kw):
        result=self.model.translate_batch(*args,**kw)
        seq=result[0].hypotheses[0]
        if not seq:
            raise ValueError("empty")
        if seq[0]!=kw["target_prefix"][0][0]:
            raise ValueError("prefix")
        if len(seq)>=255:
            raise ValueError("cap")
        return result
    def unload_model(self):
        self.model.unload_model()

def clips():
    return sorted(dev("asr"),key=lambda r:r["audio"]["frames"])

def routes(reg):
    return sorted({(r["language"],r["target_language"]) for r in dev("speech_translation")
                   if reg.route(r["language"],r["target_language"])["available"]})

class Stack:
    def __init__(self):
        t=millis()
        self.asr=Whisper()
        self.mt=Translator()
        self.mt.model=CheckedModel(self.mt.model)
        self.reg=self.mt.routes
        self.voice=Engine()
        self.load=millis()-t
        t=millis()
        self.asr(np.zeros(16000,"f"),"en")
        self.mt("Good morning.","en","vi")
        list(self.voice.chunks("en","Ready.",threading.Event()))
        self.warm=millis()-t

    def close(self):
        self.voice.close()
        self.mt.close()
        self.asr.close()

    def run(self,x:np.ndarray,src:str,targets:list[str],*,clock=True,stop=None,
            send=lambda e:None,mode="incremental",stride=4,pivot=None,rate=16000,caption_targets=()):
        if rate not in (16000,48000) or x.ndim!=1 or len(x)>rate*120:
            raise ValueError("expected up to 120 seconds of 16 or 48 kHz mono audio")
        if not 0.25<=stride<=24 or mode not in ("text","safe","whole","incremental"):
            raise ValueError("invalid stride or rendering mode")
        if not len(x) or not targets or len(set(targets))!=len(targets):
            raise ValueError("empty or duplicate")
        for dst in targets:
            route=self.reg.route(src,dst,pivot)
            if not route["asr"]["available"] or not route["mt"]["available"] or (
                mode not in ("text","safe") and dst not in caption_targets and not route["tts"]["available"]):
                raise ValueError("unsupported")
        stop=stop or threading.Event()
        begin=millis()
        now=lambda:millis()-begin
        state=dict(late_frames=0,drops=0,high_water=0,backlog_ms=0)
        events=[]
        lock=threading.Lock()
        def emit(kind,end,parent=0,**fields):
            with lock:
                if stop.is_set():
                    raise InterruptedError
                e=dict(kind=kind,id=len(events)+1,parent=parent,end=end,ms=now(),**fields)
                events.append(e)
                send(e.copy())
                return e["id"]
        def render(dst,text,end,parent):
            start=now()
            total=active=lead=0
            pcm=play=None
            peak=0
            for packet,stamp,cost in self.voice.chunks(dst,text,stop):
                if stop.is_set():
                    raise InterruptedError
                if pcm is None:
                    pcm=emit("pcm",end,parent,dst=dst,start=start)
                samples=np.frombuffer(packet,"<i2").astype(int)
                peak=max(peak,int(np.abs(samples).max()))
                if lead==total:
                    hits=np.flatnonzero(np.abs(samples)>=328)
                    lead+=int(hits[0]) if len(hits) else len(samples)
                total+=len(samples)
                active+=cost
                if total>RATE*180:
                    raise BufferError("audio budget")
                if play is None and total>=RATE*.08 and lead<total:
                    play=emit("playable",end,pcm,dst=dst,lead=lead)
            if not play:
                return emit("failure",end,parent,dst=dst,error="silent")
            return emit("drain",end,play,dst=dst,samples=total,active=active,peak=peak,
                        virtual_end=events[play-1]["ms"]+1000*total/RATE)
        def translate(text,end,parent,final):
            for dst in targets:
                if stop.is_set():
                    return
                start=now()
                try:
                    value=self.mt(text,src,dst,pivot) if text else ""
                    if not value:
                        raise ValueError("empty")
                except (ValueError,RuntimeError,TimeoutError) as exc:
                    code={"cap":"cap","prefix":"prefix","empty":"empty",
                        "input budget or tag violation":"token_budget_or_tag",
                        "invalid result":"invalid_tag_or_empty"}.get(str(exc),"timeout" if
                        isinstance(exc,TimeoutError) else "backend")
                    emit("failure",end,parent,dst=dst,error=code,final=final,start=start)
                    continue
                i=emit("mt",end,parent,dst=dst,text=value,final=final,start=start,
                       **release(text,value,src,dst))
                if final and mode not in ("safe","text") and dst not in caption_targets:
                    j=emit("shadow",end,i,dst=dst,delivery=False)
                    try:
                        render(dst,value,end,j)
                    except (RuntimeError,TimeoutError,ValueError,BufferError):
                        emit("failure",end,j,dst=dst,error="render_failed",final=True)
        r=Causal(self.asr,"replay",src,stride,rate=rate)
        jobs=[]
        segments=[]
        missed=0
        onset=None
        with ThreadPoolExecutor(1) as pool:
            def handle(e):
                nonlocal missed
                if not e["kind"].startswith("asr"):
                    return
                text=" ".join(segments+[e["text"]]).strip()
                i=emit("asr",e["source_end"],text=text,stable=e["stable_text"],
                       conflict=e["conflict"],final=e["kind"]=="asr_final")
                if e["kind"]=="asr_final":
                    segments.append(e["text"])
                elif text and not e["conflict"] and mode!="whole":
                    if jobs and not jobs[-1].done():
                        missed+=1
                    else:
                        jobs.append(pool.submit(translate,text,e["source_end"],i,False))
            stream=paced(x,rate,state) if clock else ((f,i*(rate//50)) for i,f in enumerate(frames(x,rate)))
            try:
                for f,offset in stream:
                    if stop.is_set():
                        raise InterruptedError
                    if onset is None and np.max(np.abs(f))>.005:
                        onset=offset*1000/rate
                    if mode!="whole":
                        for event in r.push(f,offset):
                            handle(event)
                end=emit("input_end",len(x))
                if mode=="whole":
                    if rate!=16000 or len(x)>480000:
                        raise ValueError("whole requires 16 kHz <=30s")
                    text,_=self.asr(x,src)
                    segments.append(text)
                    emit("asr",len(x),text=text,stable=text,conflict=False,final=True)
                else:
                    for event in r.flush():
                        handle(event)
                parent=next((e["id"] for e in reversed(events) if e["kind"]=="asr"),end)
                jobs.append(pool.submit(translate," ".join(segments).strip(),len(x),parent,True))
                for job in jobs:
                    job.result(timeout=90)
            finally:
                stream.close()
                r.close()
        return dict(src=src,targets=targets,events=events,frames=len(x),rate=rate,mode=mode,filter_delay=96 if rate==48000 else 0,
                    clock=clock,onset=onset,elapsed=now(),queue=state,coalesced=missed,
                    calls=r.count if mode!="whole" else 1,asr_ms=r.cost if mode!="whole" else
                    events[1]["ms"]-events[0]["ms"])

def compact(row):
    return [(e["kind"],round(e["ms"]),e.get("error")) for e in row["events"]]

def batch(stack):
    results=[]
    links=list(dev("speech_translation"))
    for clip in clips():
        src=clip["language"]
        paired=[r for r in links if (r["source_id"],r["alignment"])==(clip["source_id"],clip["alignment"])]
        for mode in ["whole","incremental"]:
            row=stack.run(signal(clip),src,[r["target_language"] for r in paired],clock=False,mode=mode)
            row["key"]=clip["id"]
            results.append(row)
        print(len(results),flush=True)
        atomic(Path("private/overnight/batch-part.json"),encode(results))
    return results

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--source")
    p.add_argument("--target")
    p.add_argument("--pivot")
    p.add_argument("--key")
    p.add_argument("--save",action="store_true")
    p.add_argument("--mode",choices=["whole","incremental","safe","text","batch"],default="incremental")
    a=p.parse_args()
    stack=Stack()
    try:
        if a.mode=="batch":
            rows=batch(stack)
        else:
            clip=next(c for c in clips() if a.source in (None,c["language"]) and a.key in (None,c["id"]))
            src=clip["language"]
            dst=a.target or next(b for s,b in routes(stack.reg) if s==src)
            row=stack.run(signal(clip),src,[dst],stride=2,mode=a.mode,pivot=a.pivot)
            row["key"]=clip["id"]
            rows=[row]
            print(src,dst,compact(row))
        if a.save:
            atomic(Path("private/overnight")/(a.mode+"-"+str(time.time_ns())+".json"),encode(rows))
    except (StopIteration,ValueError,RuntimeError,TimeoutError,BufferError):
        raise SystemExit("Replay unavailable. Check the development key, exact route, assets and time budget.")
    finally:
        stack.close()
