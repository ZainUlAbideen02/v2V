"""One shortest dev clip per language. Perturbations are diagnostic only."""
import time,resource
import numpy as np
from .cascade import Causal,clips,signal,Whisper,frames
from .live import errors,common
from .voice_validation import evaluate
from .acquire import atomic,encode
from .studies import ROOT

class Beam:
    def __init__(self,model):
        self.model=model
    def generate(self,*a,**kw):
        kw["beam_size"]=3
        return self.model.generate(*a,**kw)

def probe():
    rows=[]
    model=Whisper()
    native=model.model
    rng=np.random.default_rng(23)
    try:
        chosen={r["language"]:r for r in reversed(clips())}
        for lang,row in chosen.items():
            x=signal(row)
            gap=np.zeros(16000,"f")
            other=next(v for k,v in chosen.items() if k!=lang)
            for label,data in dict(base=x,fast=x,auto=x,beam=x,short_window=x,
                    quiet=x*.01,quiet_vad=x*.01,noise=x+rng.normal(0,.01,len(x)).astype("f"),
                    silence=gap,pause=np.r_[x,gap,x],mixed=np.r_[x,signal(other)],
                    interrupted=x[:12000]).items():
                model.model=Beam(native) if label=="beam" else native
                r=Causal(model,"probe","auto" if label=="auto" else lang,
                         1 if label=="fast" else 2,window=3 if label=="short_window" else 24,
                         onset=.0002 if label=="quiet_vad" else .0004)
                events=[]
                for i,f in enumerate(frames(data,16000)):
                    events.extend(r.push(f,i*320))
                events.extend(r.flush())
                text=" ".join(e["text"] for e in events if e["kind"]=="asr_final")
                ref=row["transcript"]
                if label=="mixed":ref+=" "+other["transcript"]
                if label=="pause":ref+=" "+ref
                partial=[e for e in events if e["kind"]=="asr_partial"]
                rows.append(dict(label=label,lang=lang,events=events,empty=not text,
                    errors=errors(ref,text) if label not in ("silence","interrupted") else None,
                    mismatches=sum(e["lang"]!=lang for e in partial),
                    two=sum(bool(e["stable_text"]) for e in partial),
                    three=sum(a["span"]==c["span"] and bool(common(a["text"],common(b["text"],c["text"])))
                              for a,b,c in zip(partial,partial[1:],partial[2:])),
                    peak_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
            print(lang,flush=True)
    finally:
        model.model=native
        model.close()
    return dict(probes=rows,voice=evaluate())

if __name__=="__main__":
    path=ROOT/f"probes-{time.time_ns()}.json"
    atomic(path,encode(probe()))
    print(path)
