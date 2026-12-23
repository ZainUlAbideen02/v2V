"""Optional low-level onset and bounded causal prefix gain. No futures or devices."""
from collections import deque
import numpy as np
from .cascade import Causal,frames,clips,signal,millis
from .trials import journal


def boosted(model):
    def decode(prefix,lang):
        peak=float(np.max(np.abs(prefix)))
        if 0<peak<.03:
            prefix=prefix*min(100.,.5/peak)
        return model(prefix,lang)
    return decode


class Quiet(Causal):
    def __init__(self,model,stream,src,stride):
        super().__init__(boosted(model),stream,src,stride,pre=.4)
        self.floor=deque(maxlen=15)

    def push(self,samples,offset):
        rms=float(np.mean(samples**2))**.5
        # Require modulation above the recent floor at quiet onsets. Keep
        # hysteresis for a soft segment even if the floor rises during speech.
        if not self.active:
            soft=self.floor and rms<.004 and rms>1.7*min(self.floor)
            self.onset,self.off=(.000004,.0000016) if soft else (.0004,.00016)
        self.floor.append(rms)
        return super().push(samples,offset)


def run():
    from .profiles import Profiles
    stack=Profiles()
    try:
        log=journal("quiet",["v2v/quiet.py","v2v/asr.py","v2v/whisper.py"],cost=stack.cost,stride=4,seed=23)
        rng=np.random.default_rng(23)
        for src,r in sorted({r["language"]:r for r in reversed(clips())}.items()):
            x=signal(r)
            for label,data in dict(normal=x,quiet=x*.01,silence=np.zeros(16000,"f"),
                      noise=x+rng.normal(0,.01,len(x)).astype("f"),
                      noise_only=rng.normal(0,.0001,len(x)).astype("f")).items():
                reader=Quiet(stack.asr,"quiet",src,4)
                start=millis()
                events=[]
                for i,f in enumerate(frames(data,16000)):
                    events.extend(reader.push(f,i*320))
                events.extend(reader.flush())
                text=" ".join(e["text"] for e in events if e["kind"]=="asr_final").strip()
                log(control=label,key=r["id"],src=src,calibrated=True,
                    asr=dict(text=text,events=events,elapsed=millis()-start))
    finally:stack.close()

if __name__=="__main__":run()
