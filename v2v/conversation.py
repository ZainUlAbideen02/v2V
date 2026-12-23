"""Causal prerecorded cascade. Only private, in-process PCM consumers exist."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from queue import Queue,Full,Empty
from threading import Event,Lock,Thread
from uuid import uuid4

import numpy as np
import regex
from .cascade import frames, millis
from .intent import Decision
from .live import units
from .media import Track
from .profiles import recognizer,translate
from .voice import RATE
from .quiet import Quiet


def generation_loop(text):
    """Flag sustained decoder loops without deleting legitimate short repetitions."""
    return any(len(m[0])>=max(60,len(text)/2) for m in regex.finditer(r"(.{3,80}?)\1{5,}",text))


class Receiver:
    """An isolated decoder and virtual playback clock for one utterance/target."""
    def __init__(self,route,stop,speed=1):
        self.route,self.stop,self.speed=route,stop,speed
        self.tail=0.
        self.frames=0
        self.seen=set()

    def consume(self,route,decision,chunks,now,notify):
        if route!=self.route or decision in self.seen:
            raise ValueError("wrong subscription or duplicate decision")
        self.seen.add(decision)
        sent,received=sha256(),sha256()
        track=Track()
        count=n=loud=0
        first=played=False
        previous=self.frames

        def decode(flush):
            nonlocal count,loud,played
            if self.stop.is_set():
                raise InterruptedError
            packet=track.pull(flush)
            if "pcm" not in packet:
                return
            offset,pcm=packet["pcm"]
            if offset!=previous+count or packet["lost"] or not pcm or len(pcm)%2:
                raise ValueError("non-contiguous PCM")
            received.update(pcm)
            samples=np.frombuffer(pcm,"<i2").astype(int)
            count+=len(samples)
            loud+=int((np.abs(samples)>=328).sum())
            if not played and count>=RATE*.08 and loud>=RATE*.01:
                self.tail=max(now(),self.tail)
                notify("playable",buffer=count,loud=loud,virtual_start=self.tail)
                played=True

        for packet,_,_ in chunks:
            if self.stop.is_set():
                raise InterruptedError
            if not first:
                notify("pcm",offset=previous)
                first=True
            for i in range(0,len(packet),882):
                part=packet[i:i+882]
                sent.update(part)
                track.push(n,(self.frames,part))
                self.frames+=len(part)//2
                n+=1
                decode(False)
                if self.frames-previous>RATE*120:
                    raise BufferError("render limit")
        while track.frames:
            decode(True)
        if not played or sent.digest()!=received.digest() or previous+count!=self.frames:
            raise ValueError("silent or corrupt buffer")
        self.tail+=1000*count/(RATE*self.speed)
        notify("consumed",offset=previous,samples=count,packets=n,virtual_end=self.tail,
               digest=received.hexdigest(),verified=True)


def release(x,origin,stop,state):
    """Independent absolute 20 ms deadlines. Reject overload without skipping audio."""
    q=Queue(400)
    done=Event()
    closed=Event()
    def producer():
        try:
            for i,f in enumerate(frames(x,16000)):
                end=i*320+len(f)
                due=origin+end/16
                if stop.is_set() or closed.wait(max(0,due-millis())/1000):
                    break
                state["drift"]=max(state["drift"],millis()-due)
                try:
                    q.put_nowait((i*320,f,due))
                except Full:
                    state["rejected"]=len(x)-i*320
                    break
                state["released"]=end
                state["high"]=max(state["high"],q.qsize())
        finally:
            done.set()
    thread=Thread(target=producer)
    thread.start()
    try:
        while not done.is_set() or not q.empty():
            if stop.is_set():
                raise InterruptedError
            try:
                offset,f,due=q.get(timeout=.02)
            except Empty:
                continue
            state["backlog"]=max(state["backlog"],millis()-due)
            yield offset,f
        if state["rejected"]:
            raise BufferError("capture overload")
    finally:
        closed.set()
        thread.join()


def run(stack,x,src,targets,*,profile,retry=False,calibrated=False,stop=None,send=lambda e:None,
        speaker="replay",generation=0,caption_targets=(),origin=None,tail=None):
    if profile not in stack.models or not 0<len(x)<=16000*120 or x.ndim!=1:
        raise ValueError("unavailable profile or invalid input")
    if not targets or len(set(targets))!=len(targets):
        raise ValueError("invalid subscriptions")
    for dst in targets:
        route=stack.reg.route(src,dst)
        if not (route["asr"]["available"] and route["mt"]["available"] and
                (dst in caption_targets or route["tts"]["available"])):
            raise ValueError("unsupported route")
    stop=stop or Event()
    uid=uuid4().hex
    events=[]
    lock=Lock()
    state=dict(drift=0.,high=0,released=0,rejected=0,coalesced=0,backlog=0.,pending=0)
    policies={d:Decision(src,d,stack.reg) for d in targets}
    sinks={d:Receiver((uid,speaker,generation,d),stop) for d in targets}
    r=(Quiet if calibrated else recognizer)(stack.models[profile],uid,src,2)
    origin=millis() if origin is None else origin
    for d in sinks:
        sinks[d].tail=max(0,(tail or {}).get(d,0)-origin)
    now=lambda:millis()-origin
    def emit(kind,end,parent=0,**data):
        with lock:
            if stop.is_set():
                raise InterruptedError
            event=dict(kind=kind,id=len(events)+1,parent=parent,ms=now(),end=end,uid=uid,
                       released=state["released"],generation=generation,speaker=speaker,
                       src=src,profile=profile,delivery=False,**data)
            events.append(event)
            send(event.copy())
            return event
    latest=0

    def process(asr,final):
        for dst in targets:
            if stop.is_set():
                raise InterruptedError
            start=now()
            p=policies[dst]
            clause="" if final or asr["conflict"] else p.clause(asr["text"],asr["stable"])
            result=translate(stack.mt,clause or asr["text"],src,dst,retry)
            end=asr["end"]
            if result["error"]:
                emit("failure",end,asr["id"],dst=dst,final=final,**result)
                continue
            mt=emit("mt",end,asr["id"],dst=dst,final=final,age=start-asr["ms"],clause=clause,**result)
            if generation_loop(mt["text"]):
                emit("failure",end,mt["id"],dst=dst,error="generation_loop",final=final)
                continue
            if asr["id"]!=latest and not final:
                emit("superseded",end,mt["id"],dst=dst)
                continue
            sink=sinks[dst]
            debt=max(0,sink.tail-now())
            decision=p.push(asr["text"],mt["text"],len(units(asr["stable"])),now(),
                            final,debt,pause=asr["pause"],revision=asr["conflict"],clause=clause)
            eligible=bool(decision["delta"])
            # A legacy final probe is never a commitment. Do not replay committed
            # prefixes or render any remainder after a conflicting decision.
            diagnostic=final and not p.fixed and not p.conflict and debt<=1500
            approval=emit("decision",end,mt["id"],dst=dst,debt=debt,eligible=eligible,
                          diagnostic=diagnostic,**{k:v for k,v in decision.items() if k!="delivery"})
            if dst in caption_targets or not (eligible or diagnostic):
                continue
            parent=approval["id"]
            def notify(kind,**data):
                nonlocal parent
                parent=emit(kind,end,parent,dst=dst,decision=approval["id"],eligible=eligible,
                            voice=stack.voice.profiles[dst],**data)["id"]
            try:
                chunks=stack.voice.chunks(dst,decision["delta"] if eligible else mt["text"],stop)
                sink.consume((uid,speaker,generation,dst),parent,chunks,now,notify)
            except (ValueError,RuntimeError,BufferError,TimeoutError):
                emit("failure",end,approval["id"],dst=dst,error="render_failed",final=final)

    segments=[]
    pending=None
    last=None
    def handle(e):
        nonlocal last,pending,latest
        if not e["kind"].startswith("asr"):
            return
        text=" ".join(segments+[e["text"]]).strip()
        stable=" ".join(segments+[e["stable_text"]]).strip()
        last=emit("asr",e["source_end"],text=text,stable=stable,conflict=e["conflict"],
                  revision=e["revision"],span=e["span"],pause=r.silence>=3200,
                  final=e["kind"]=="asr_final")
        latest=last["id"]
        if last["final"]:
            segments.append(e["text"])
        if text and last["end"]<len(x):
            if pending and not pending.done():
                state["coalesced"]+=1
            else:
                if pending:pending.result()
                pending=pool.submit(process,last,False)
                state["pending"]=1

    onset=None
    stream=release(x,origin,stop,state)
    with ThreadPoolExecutor(1) as pool:
        try:
            for offset,f in stream:
                if onset is None and np.max(np.abs(f))>.005:
                    onset=offset/16
                for e in r.push(f,offset):
                    handle(e)
            emit("input_end",len(x))
            for e in r.flush():
                handle(e)
            if pending:pending.result(timeout=90)
            if last and last["text"]:
                pool.submit(process,last,True).result(timeout=90)
            else:
                emit("failure",len(x),error="no_speech",final=True)
        finally:
            stream.close()
            r.close()
    return dict(uid=uid,origin=origin,frames=len(x),src=src,targets=targets,speaker=speaker,
                profile=profile,generation=generation,queue=state,events=events,elapsed=now(),
                calls=r.count,asr_ms=r.cost,onset=onset,retry=retry,calibrated=calibrated)
