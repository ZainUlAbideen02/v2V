"""Local independent clients with simultaneous prerecorded tracks."""
import threading,json,time
from urllib.request import Request,build_opener,ProxyHandler
from .transport import server
from .cascade import Stack
from .audit_runs import require,save

def client(http):
    url=f"http://127.0.0.1:{http.server_port}"
    opener=build_opener(ProxyHandler({}))
    def call(op,**args):
        req=Request(url+"/control",json.dumps(dict(op=op,**args)).encode(),
                    headers={"Origin":url,"X-V2V":"local"})
        with opener.open(req,timeout=6) as f:
            return json.load(f)
    return call

def exercise(http):
    a,b=client(http),client(http)
    x,y=http.rooms.default
    left=a("create",src=x,dst=x)
    right=b("join",room=left["room"],src=y,dst=y)
    ka,kb=left["key"],right["key"]
    a("start",key=ka)
    b("start",key=kb)
    deadline=time.monotonic()+60
    while time.monotonic()<deadline:
        one,two=a("poll",key=ka),b("poll",key=kb)
        if one["state"]==two["state"]=="complete":
            break
        time.sleep(.1)
    for p,q,d in [(one,two,x),(two,one,y)]:
        require(list(p["feeds"])==[q["id"]])
        f=p["feeds"][q["id"]]
        require(f["dst"]==d and f.get("samples",0)>0 and f["target"])
    a("start",key=ka)
    a("mute",key=ka)
    require(not b("poll",key=kb)["feeds"])
    b("leave",key=kb)
    a("leave",key=ka)
    return http.rooms.runs.copy()

if __name__=="__main__":
    stack=Stack()
    http=server(stack,{})
    threading.Thread(target=http.serve_forever,daemon=True).start()
    try:
        results=exercise(http)
        print(results)
        save(9,results,["v2v/duplex.py","v2v/transport.py"],"real concurrent loopback replay, then interrupt")
    finally:
        http.shutdown()
        http.server_close()
        http.rooms.close()
        stack.close()
