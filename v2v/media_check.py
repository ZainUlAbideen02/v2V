"""Replay to private silent consumer. No bridge to the browser transport."""
import hashlib,json
import numpy as np
from .cascade import Stack,clips,routes,signal
from .studies import ROOT,require,save
from .audit_runs import check
from .media import Track

class Observer:
    def __init__(self,engine):
        self.engine=engine
        self.sent=hashlib.sha256()
        self.received=hashlib.sha256()
        self.n=self.samples=0
    def chunks(self,dst,text,stop):
        track=Track()
        def read(packet):
            if packet.get("pcm"):
                require(not packet["lost"] and not stop.is_set())
                self.received.update(packet["pcm"])
                self.samples+=len(packet["pcm"])//2
        for data,t,c in self.engine.chunks(dst,text,stop):
            self.sent.update(data)
            for i in range(0,len(data),882):
                track.push(self.n,data[i:i+882])
                self.n+=1
                read(track.pull(False))
            yield data,t,c
        while track.frames:read(track.pull(True))
    def close(self):self.engine.close()

def exercise():
    s=Stack()
    try:
        s.voice=v=Observer(s.voice)
        clip=clips()[0]
        x=signal(clip)
        src=clip["language"]
        dst=next(b for a,b in routes(s.reg) if a==src)
        row=s.run(np.repeat(x,3),src,[dst],rate=48000,stride=2)
        check(row)
        drain,=[e for e in row["events"] if e["kind"]=="drain"]
        require(v.samples==drain["samples"] and v.sent.digest()==v.received.digest())
        return dict(src=src,dst=dst,packets=v.n,samples=v.samples,source_samples=len(x)*3,
                    filter_delay=row["filter_delay"],rate=22050,delivery=False,
                    playable_ms=next(e["ms"] for e in row["events"] if e["kind"]=="playable"))
    finally:s.close()

if __name__=="__main__":
    log=max(ROOT.glob("media-*.log"))
    records=[json.loads(line) for line in log.read_text().splitlines()]
    require(sorted(x["hz"] for x in records)==[600,1000] and all(
        x["samples"]==4800 and x["devices"]==0 and x["lost"]==1 and x["sequence"]==[0,1,2,4,5]
        for x in records))
    save(15,[dict(browser=records,run=log.stem),exercise()],
         ["v2v/media.py","v2v/media_check.py","integrations/media.cjs","integrations/local_browser.py"],
         "Chrome loopback generated packets and isolated real 48 kHz replay")
