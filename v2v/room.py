"""In-memory rooms. Every replay snapshots its intended subscriptions."""
import threading,time,secrets
from concurrent.futures import ThreadPoolExecutor
from .cascade import clips,signal,routes

def token():
    return secrets.token_urlsafe(18)

class Rooms:
    def __init__(self,stack):
        self.stack=stack
        self.items=clips()
        self.sources=sorted({c["language"] for c in self.items})
        self.default=routes(stack.reg)[0]
        self.lock=threading.RLock()
        self.members={}
        self.pool=ThreadPoolExecutor(2)
        self.active={}
        self.runs=[]

    def validate(self,src,dst,text):
        if src not in self.sources or type(text)!=bool:
            raise ValueError("Choose an available prerecorded source")
        r=self.stack.reg.route(src,dst)
        if dst not in self.stack.reg.codes["mt"] and src!=dst:
            raise ValueError("Unknown listening language")
        if not r["mt"]["available"] or not r["asr"]["available"]:
            raise ValueError("Unsupported language direction")
        if not text and not r["tts"]["available"]:
            raise ValueError("Voice unavailable. Choose captions only")

    def expire(self):
        for k,m in list(self.members.items()):
            if time.monotonic()-m["seen"]>600:
                self.invalidate(k)
                del self.members[k]

    def invalidate(self,key):
        m=self.members[key]
        for peer in self.members.values():
            peer["feeds"].pop(m["id"],None)
        m["epoch"]+=1
        m["feeds"].clear()
        m["state"]="ready"
        for owner,(stop,audience) in list(self.active.items()):
            audience.pop(key,None)
            if owner==key or not audience:
                stop.set()
                for peer in audience:
                    self.members[peer]["feeds"].pop(m["id"],None)

    def command(self,op,key="",room="",src="",dst="",text=False):
        with self.lock:
            self.expire()
            if op in ("join","create","solo"):
                self.validate(src,dst,text)
                if len(self.members)>=128:
                    raise ValueError("Local capacity reached")
                if op=="join" and not any(m["room"]==room and not m["solo"] for m in self.members.values()):
                    raise ValueError("Room unavailable")
                key=token()
                self.members[key]=dict(id=token()[:10],room=room if op=="join" else token(),
                    solo=op=="solo",src=src,dst=dst,text=text,epoch=0,muted=False,feeds={},
                    state="ready",seen=time.monotonic())
            if key not in self.members:
                raise ValueError("Session expired. Join again")
            m=self.members[key]
            m["seen"]=time.monotonic()
            if op in ("leave","mute","stop","clear","change","reconnect"):
                if op=="change":
                    self.validate(src,dst,text)
                self.invalidate(key)
                if op=="leave":
                    del self.members[key]
                    return {}
                if op=="mute":
                    m["muted"]=not m["muted"]
                if op=="change":
                    m.update(src=src,dst=dst,text=text)
                if op=="reconnect":
                    del self.members[key]
                    key=token()
                    self.members[key]=m
            elif op=="start":
                self.start(key)
            elif op not in ("join","solo","create","poll"):
                raise ValueError("Unknown operation")
            peers=[dict(id=p["id"],src=p["src"],dst=p["dst"],muted=p["muted"],text=p["text"],state=p["state"])
                   for p in self.members.values() if p["room"]==m["room"]]
            return dict(key=key,room=m["room"],id=m["id"],solo=m["solo"],muted=m["muted"],
                        state=m["state"],peers=peers,feeds={k:v.copy() for k,v in m["feeds"].items()})

    def start(self,key):
        m=self.members[key]
        if m["muted"] or key in self.active or len(self.active)>=2:
            raise ValueError("Muted or busy. Retry after the current replay stops")
        audience={k:p["epoch"] for k,p in self.members.items()
                  if p["room"]==m["room"] and (m["solo"] or k!=key)}
        if not audience:
            raise ValueError("Join from another tab first")
        for k in audience:
            p=self.members[k]
            self.validate(m["src"],p["dst"],p["text"])
        targets=sorted({self.members[k]["dst"] for k in audience})
        only_text=all(self.members[k]["text"] for k in audience)
        caption_targets=set(targets)-{self.members[k]["dst"] for k in audience if not self.members[k]["text"]}
        stop=threading.Event()
        self.active[key]=(stop,audience)
        m["state"]="running"
        for k in audience:
            self.members[k]["feeds"][m["id"]]=dict(src=m["src"],dst=self.members[k]["dst"],stage="waiting")
        self.pool.submit(self.worker,key,m["id"],m["src"],targets,only_text,caption_targets,stop,audience)

    def worker(self,key,speaker,src,targets,only_text,caption_targets,stop,audience):
        def send(e):
            with self.lock:
                if stop.is_set():
                    return
                for k,epoch in audience.items():
                    p=self.members.get(k)
                    if not p or p["epoch"]!=epoch or e.get("dst",p["dst"])!=p["dst"]:
                        continue
                    feed=p["feeds"][speaker]
                    kind=e["kind"]
                    if p["text"] and kind in ("pcm","playable","shadow","drain"):
                        continue
                    feed.update(stage=kind,ms=round(e["ms"]))
                    if kind=="asr":
                        feed.update(source=e["text"],stable=e["stable"],conflict=e["conflict"])
                    elif kind=="mt":
                        feed.update(target=e["text"],final=e["final"],error="")
                    elif kind=="failure":
                        feed.update(error=e["error"])
                        if e["error"] not in ("silent","render_failed"):
                            feed["target"]=""
                    elif kind=="input_end":
                        feed["end"]=e["ms"]
                    elif kind=="playable":
                        feed.update(playable=round(e["ms"]),early="end" not in feed)
                    elif kind=="drain":
                        feed.update(samples=e["samples"],drain=round(e["virtual_end"]))
        status="complete"
        try:
            clip=next(c for c in self.items if c["language"]==src)
            r=self.stack.run(signal(clip),src,targets,stop=stop,send=send,stride=2,
                             mode="text" if only_text else "incremental",caption_targets=caption_targets)
            with self.lock:
                if not stop.is_set():
                    for k in audience:
                        self.members[k]["feeds"][speaker]["backlog"]=round(r["queue"]["backlog_ms"])
                    self.runs.append(dict(src=src,targets=targets,asr=r["calls"],listeners=len(audience),
                        mt=sum(e["kind"] in ("mt","failure") for e in r["events"]),
                        pcm=sum(e["kind"]=="drain" for e in r["events"]),elapsed=r["elapsed"],
                        backlog=r["queue"]["backlog_ms"]))
                    self.runs=self.runs[-32:]
        except InterruptedError:
            status="cancelled"
        except Exception:
            status="error"
        finally:
            with self.lock:
                self.active.pop(key,None)
                if key in self.members:
                    self.members[key]["state"]="cancelled" if stop.is_set() else status

    def close(self):
        with self.lock:
            for stop,_ in self.active.values():
                stop.set()
            self.members.clear()
        self.pool.shutdown(cancel_futures=True)
