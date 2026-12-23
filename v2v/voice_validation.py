"""Generic profile controls on original phrases. No audio output."""
import ctypes as c
import numpy as np
from threading import Event
from .voice import Engine,RATE
from .synthesis import FIXTURES
from .measure import millis
from .audit_runs import require,ROOT,atomic,encode

def evaluate():
    v=Engine()
    try:
        lib=v.lib
        lib.espeak_SetParameter.argtypes=[c.c_int,c.c_int,c.c_int]
        rows=[]
        for lang,sentences in FIXTURES.items():
            for rate,pitch,separate in [(175,50,False),(185,50,False),(175,54,False),(175,50,True)]:
                require(lib.espeak_SetParameter(1,rate,0)==0 and lib.espeak_SetParameter(3,pitch,0)==0)
                chunks=[]
                start=millis()
                boundary=None
                for phrase in (sentences if separate else [" ".join(sentences)]):
                    before=len(chunks)
                    chunks.extend(v.chunks(lang,phrase,Event()))
                    require(len(chunks)>before)
                    if separate and boundary is None:
                        boundary=sum(len(p)//2 for p,_,_ in chunks)
                raw=b"".join(p for p,_,_ in chunks)
                x=np.frombuffer(raw,"<i2").astype(int)
                loud=np.flatnonzero(abs(x)>=328)
                require(len(loud)>0 and np.isfinite(x).all())
                require(all(a[1]<=b[1] for a,b in zip(chunks,chunks[1:])))
                rows.append(dict(lang=lang,rate=rate,pitch=pitch,separate=separate,
                    samples=len(x),duration=len(x)*1000/RATE,first=chunks[0][1]-start,
                    lead=int(loud[0])*1000/RATE,clipped=int(((x==-32768)|(x==32767)).sum()),
                    peak=int(abs(x).max()),tail=int(abs(x[-1])),packets=len(chunks),
                    active=sum(t for _,_,t in chunks),
                    join_step=int(abs(x[boundary]-x[boundary-1])) if boundary else None))
        return rows
    finally:
        v.close()

if __name__=="__main__":
    rows=evaluate()
    atomic(ROOT/"voice-controls.json",encode(rows))
    for row in rows:
        print(row["lang"],row["rate"],row["pitch"],row["separate"],row["samples"],row["clipped"])
