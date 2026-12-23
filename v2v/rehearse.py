"""Two separate HTTP clients, simultaneous causal replays, private receipts."""
import argparse
from itertools import combinations
import threading,time
from .cascade import Stack,routes,signal,millis
from .profiles import Profiles
from .product import build
from .model_demo import select
from .duplex import client
from .trials import journal
from .audit_runs import require

FILES=["v2v/"+p+".py" for p in ("conversation","conversation_rooms","intent","profiles",
       "product","cascade","rehearse","room","transport","asr","media","voice","quality","mt","quiet","supervised")]


def pair(http,a,b,index,profile,legacy,observations,log):
    calls=[client(http),client(http)]
    prefs={} if legacy else dict(profile=profile,sample=str(index))
    first=calls[0]("create",src=a,dst=a,**prefs)
    users=[first,calls[1]("join",room=first["room"],src=b,dst=b,**prefs)]
    observations.clear()
    try:
        wall=time.time()
        start=millis()
        for call,u in zip(calls,users):
            call("start",key=u["key"])
        while millis()-start<120000:
            views=[call("poll",key=u["key"]) for call,u in zip(calls,users)]
            if all(v["state"]!="running" for v in views):
                break
            time.sleep(.08)
        else:raise TimeoutError("rehearsal")
        for i,(src,dst) in enumerate(((a,b),(b,a))):
            feeds=views[1-i]["feeds"]
            require(set(feeds)=={users[i]["id"]})
            f=feeds[users[i]["id"]]
            require((f["src"],f["dst"])==(src,dst))
            row=observations.get(src)
            receipt={k:f.get(k) for k in ("profile","generation","verified","samples","playable",
                       "early","error","final","candidate","scheduled","delivery")}
            receipt["caption"]=bool(f.get("target") and f.get("final"))
            log(index=index,src=src,dst=dst,receipt=receipt,state=views[i]["state"],row=row,
                gap=abs(1000*(time.time()-wall)-(millis()-start)))
            print(src,dst,index,views[i]["state"],f.get("playable"),f.get("early"),flush=True)
            if not row or "failure" in row or views[i]["state"]!="complete":
                require(views[i]["state"]=="error")
                continue
            if not legacy:
                require(row["speaker"]==users[i]["id"] and f["profile"]==profile and
                        row["generation"]==f["generation"] and not f["delivery"])
    finally:
        for call,u in zip(calls,users):
            call("leave",key=u["key"])


def rehearse(profile,legacy=False,scope="all"):
    obs={}
    def observe(row,key):
        obs[row["src"]]=dict(row,key=key)
    stack=Stack() if legacy else Profiles(profile)
    try:
        if legacy:
            select(stack,profile)
            original=stack.run
            def measured(*args,**kw):
                origin=millis()
                try:
                    row=original(*args,**kw)
                except (ValueError,BufferError,TimeoutError,RuntimeError) as exc:
                    obs[args[1]]=dict(failure=type(exc).__name__,origin=origin,frames=len(args[0]),
                        message="discontinuous" if "missing frame" in str(exc) else "backend")
                    raise
                obs[row["src"]]=dict(row,origin=origin)
                return row
            stack.run=measured
        http=build(stack,observe)
        thread=threading.Thread(target=http.serve_forever)
        thread.start()
        try:
            rooms=http.rooms
            groups={s:[c for c in rooms.items if c["language"]==s] for s in rooms.sources}
            available=set(routes(stack.reg))
            log=journal("legacy" if legacy else "duo",FILES,profile=profile,scope=scope,
                        stride=2,cost=getattr(stack,"cost",dict(load=stack.load,warm=stack.warm)))
            failures=0
            for a,b in combinations(sorted(groups),2):
                if (a,b) not in available or (b,a) not in available:continue
                n=min(len(groups[a]),len(groups[b]))
                indices={"short":[0],"long":[n-1],"all":[0,n//2,n-1],"full":range(n)}[scope]
                for i in indices:
                    if legacy:
                        rooms.items=[items[i] for items in groups.values()]
                    pair(http,a,b,i,profile,legacy,obs,log)
                    failures+=sum(k not in obs or "failure" in obs[k] for k in (a,b))
                    if scope=="short" and not legacy:
                        from .conversation_score import trace
                        for row in obs.values():
                            trace(row)
                            require(any(e["kind"]=="mt" and e["final"] for e in row["events"]))
                            require(any(e["kind"]=="consumed" and e["verified"] for e in row["events"]))
            if failures and scope=="short":
                raise RuntimeError("Incomplete two-way smoke")
        finally:
            http.shutdown()
            thread.join()
            http.server_close()
            http.rooms.close()
    finally:
        stack.close()

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--profile",choices=["tiny","small"],default="tiny")
    p.add_argument("--legacy",action="store_true")
    p.add_argument("--scope",choices=["short","long","all","full"],default="all")
    rehearse(**vars(p.parse_args()))
