"""Compare per-source sharing with isolated repeats and synthetic subscribers."""
import threading,time
from types import SimpleNamespace
import psutil
from .duplex import client,server
from .audit_runs import require,save,stats
from .cascade import Stack,millis

def simulate(stack,n):
    def fake(x,src,targets,send,**kw):
        for dst in targets:
            send(dict(kind="mt",dst=dst,text=dst,final=True,ms=10))
        return dict(calls=1,elapsed=10,events=[],queue=dict(backlog_ms=0))
    from .room import Rooms
    rooms=Rooms(SimpleNamespace(reg=stack.reg,run=fake))
    try:
        src=rooms.default[0]
        other=[s for s in rooms.sources if s!=src]
        begin=millis()
        p=rooms.command("create",src=src,dst=src)
        listeners=[rooms.command("join",room=p["room"],src=src,dst=other[i%2]) for i in range(n)]
        rooms.command("start",key=p["key"])
        rooms.pool.shutdown()
        for i,q in enumerate(listeners):
            f=rooms.command("poll",key=q["key"])["feeds"]
            require(list(f)==[p["id"]] and f[p["id"]]["target"]==other[i%2])
        return dict(simulated_listeners=n,targets=len(rooms.runs[0]["targets"]),wall=millis()-begin)
    finally:
        rooms.close()

def study(stack):
    http=server(stack,{})
    threading.Thread(target=http.serve_forever,daemon=True).start()
    try:
        a=client(http)
        src=http.rooms.default[0]
        first,second=[s for s in http.rooms.sources if s!=src][:2]
        p=a("create",src=src,dst=first)
        peers=[]
        for dst in [first,second,first]:
            call=client(http)
            q=call("join",room=p["room"],src=dst,dst=dst)
            peers.append((call,q["key"],dst))
        def wait():
            start=millis()
            a("start",key=p["key"])
            while millis()-start<60000:
                if a("poll",key=p["key"])["state"]=="complete":
                    return
                time.sleep(.05)
            raise TimeoutError
        wait()
        def read(call,key,dst):
            feeds=call("poll",key=key)["feeds"]
            require(list(feeds)==[p["id"]])
            f=feeds[p["id"]]
            require(f["dst"]==dst and f["final"] and f["samples"]>0)
            return f["target"]
        values=[read(*args) for args in peers]
        require(values[0]==values[2])
        for call,key,dst in peers:
            call("leave",key=key)
        for i,(call,key,dst) in enumerate(peers):
            q=call("join",room=p["room"],src=dst,dst=dst)
            wait()
            require(values[i]==read(call,q["key"],dst))
            call("leave",key=q["key"])
        runs=http.rooms.runs
        return [dict(real=runs,latency=stats([r["elapsed"] for r in runs]),
                     rss=psutil.Process().memory_info().rss,matching_targets=3)]
    finally:
        http.shutdown()
        http.server_close()
        http.rooms.close()

if __name__=="__main__":
    stack=Stack()
    try:
        data=study(stack)+[simulate(stack,n) for n in (1,10,100)]
        print(data)
        save(11,data,["v2v/fanout.py","v2v/room.py"],"real four-client fan-out and separate simulated counts")
    finally:
        stack.close()
