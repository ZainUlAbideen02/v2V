"""Local release gates. No publication, participant data, capture or listening."""
from .cascade import Stack
from .fanout import simulate,study
from .duplex import exercise
from .product import build,inventory
from .studies import ROOT,save,require
from .acquire import atomic,encode
import json,threading,time,random

PHRASES={"ja":"今日は雨ですか。","ar":"لا تفتح الباب.","zh":"请等十五分钟。","hi":"क्या हम चलें?",
         "de":"Mina, Mina, bitte warten.","es":"No son quince, son cincuenta."}

def smoke(s):
    rows=[]
    for src,text in PHRASES.items():
        dst=next((d for d in sorted(PHRASES) if d!=src and s.reg.leg(src,d)),None)
        if not dst:
            rows.append(dict(src=src,available=False))
            continue
        try:
            value=s.mt(text,src,dst)
            outcome="nonempty" if value else "empty"
        except ValueError:
            outcome="guarded"
        rows.append(dict(src=src,dst=dst,outcome=outcome))
    return rows

def run():
    s=Stack()
    try:
        http=build(s)
        worker=threading.Thread(target=http.serve_forever)
        worker.start()
        try:
            duplex=exercise(http)
            coverage=inventory(s.reg,http.rooms.sources)
        finally:
            http.shutdown()
            worker.join()
            http.server_close()
            http.rooms.close()
        fanout=study(s)[0]
        require(len(fanout["real"])==4 and len(duplex)==2)
        return [dict(two_sources=duplex),fanout,simulate(s,100),dict(smoke=smoke(s)),
            dict(coverage={k:len(v["local"]) for k,v in coverage["stages"].items()},
                 replay=coverage["replay"],delivery=False)]
    finally:s.close()

if __name__=="__main__":
    log=max(ROOT.glob("release-*.log"))
    records=[json.loads(line) for line in log.read_text().splitlines()]
    require(len(records)>=8 and all(type(x)==str for x in records))
    save(17,[dict(browser=records,run=log.stem)]+run(),
         ["v2v/product.py","v2v/validation.py","v2v/web/research.js","v2v/web/research.css",
          "v2v/web/app.js","v2v/web/index.html","v2v/web/style.css","integrations/release.cjs",
          "v2v/fanout.py","v2v/duplex.py","v2v/room.py","v2v/transport.py"],
         "Real two-source overlap and four-client sharing, 100 simulated listeners, authored text probes")
