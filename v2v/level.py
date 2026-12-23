"""Optional causal gain on the decoder's already observed prefix."""
import numpy as np
from .profiles import Profiles
from .trials import journal
from .paired import clips,signal,decode


def level(model):
    def recognize(x,lang):
        peak=float(abs(x).max())
        if .0001<peak<.03:
            x=x*min(100.,.5/peak)
        return model(x,lang)
    return recognize


if __name__=="__main__":
    s=Profiles()
    try:
        log=journal("gain",["v2v/level.py","v2v/profiles.py","v2v/paired.py"],cost=s.cost,stride=4,seed=23)
        rng=np.random.default_rng(23)
        for src,r in sorted({r["language"]:r for r in reversed(clips())}.items()):
            x=signal(r)
            for label,data in dict(normal=x,quiet=x*.01,silence=np.zeros(16000,"f"),
                      noise=x+rng.normal(0,.01,len(x)).astype("f"),
                      noise_only=rng.normal(0,.0001,len(x)).astype("f")).items():
                log(control=label,key=r["id"],src=src,calibrated=True,
                    asr=decode(level(s.asr),data,src,True))
    finally:s.close()
