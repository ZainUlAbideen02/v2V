"""Offline 4 s recognition, paired MT and independent detector controls."""
from collections import defaultdict
import numpy as np
from .profiles import Profiles,recognizer,translate,millis
from .trials import journal
from .cascade import clips,signal,dev,frames

def decode(model,x,src,calibrated=False):
    r=recognizer(model,"paired",src,4,calibrated)
    start=millis()
    events=[]
    for i,f in enumerate(frames(x,16000)):
        events.extend(r.push(f,i*320))
    events.extend(r.flush())
    text=" ".join(e["text"] for e in events if e["kind"]=="asr_final").strip()
    return dict(events=events,elapsed=millis()-start,text=text)

def run():
    stack=Profiles()
    try:
        log=journal("paired",["v2v/"+n+".py" for n in ("profiles","paired","asr","quality","mt","cascade","whisper","upgrade")],
                    cost=stack.cost,stride=4,seed=23)
        links=defaultdict(list)
        for r in dev("speech_translation"):
            links[r["source_id"],r["alignment"]].append(r)
        items=clips()
        for profile,model in stack.models.items():
            for i,r in enumerate(items):
                src=r["language"]
                row=decode(model,signal(r),src)
                outputs=[]
                for ref in links[r["source_id"],r["alignment"]]:
                    dst=ref["target_language"]
                    outputs.append(dict(key=ref["id"],dst=dst,**translate(stack.mt,row["text"],src,dst,True)))
                log(profile=profile,key=r["id"],src=src,asr=row,mt=outputs)
                if i%5==4:print(profile,i+1,flush=True)
        rng=np.random.default_rng(23)
        for src,r in sorted({r["language"]:r for r in reversed(items)}.items()):
            x=signal(r)
            for label,data in dict(normal=x,quiet=x*.01,silence=np.zeros(16000,"f"),
                      noise=x+rng.normal(0,.01,len(x)).astype("f"),
                      noise_only=rng.normal(0,.0001,len(x)).astype("f")).items():
                for calibrated in (False,True):
                    log(control=label,key=r["id"],src=src,calibrated=calibrated,
                        asr=decode(stack.asr,data,src,calibrated))
    finally:
        stack.close()

if __name__=="__main__":run()
