"""One verified model per size and one process-wide generic synthesizer."""
from copy import copy
import numpy as np
import regex
from .cascade import Stack, Causal, CheckedModel, millis
from .quality import Retry
from .upgrade import Small


class Profiles(Stack):
    def __init__(self,default="tiny"):
        super().__init__()
        self.models={"tiny":self.asr}
        self.default=default
        self.cost={"tiny_stack":dict(load=self.load,warm=self.warm)}
        start=millis()
        try:
            model=Small()
            loaded=millis()
            model(np.zeros(16000,"f"),"en")
            self.models["small"]=model
            self.cost["small"]=dict(load=loaded-start,warm=millis()-loaded)
        except (OSError,RuntimeError,ValueError):
            if default=="small":
                self.close()
                raise ValueError("Small unavailable. Check local weights or explicitly select Tiny.") from None

    def close(self):
        if "small" in self.models:
            self.models["small"].close()
        super().close()


def recognizer(model,stream,src,stride,calibrated=False):
    # Keep a 300 ms pre-roll and changing-energy test. Lower both hysteresis
    # limits coherently for low-amplitude input. Do not normalize the recording.
    opts=dict(onset=.00004,off=.000016) if calibrated else {}
    return Causal(model,stream,src,stride,**opts)


class Attempts:
    def __init__(self,model):
        self.model=model
        self.times=[]

    def translate_batch(self,*a,**kw):
        start=millis()
        try:
            return self.model.translate_batch(*a,**kw)
        finally:
            self.times.append(millis()-start)


def translate(mt,text,src,dst,retry):
    # Request-local wrapper. Never mutate the shared translator or its decoder.
    view=copy(mt)
    calls=Attempts(mt.model.model)
    view.model=(Retry if retry else CheckedModel)(calls)
    start=millis()
    error=None
    try:
        output=view(text,src,dst)
    except ValueError as exc:
        error=str(exc) if str(exc) in ("cap","prefix","empty","invalid result") else "invalid_input"
        output=""
    repeated=bool(regex.search(r"(.{4,}?)\1{2,}",output))
    return dict(text=output,error=error,elapsed=millis()-start,attempts=calls.times,
                cap=error=="cap" or len(calls.times)>1,repeated=repeated)
