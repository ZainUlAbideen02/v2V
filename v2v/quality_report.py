"""Combine exactly one completed pair of local experiments."""
import json,sys
from .studies import save,ROOT
from .quality import summary
from .audit_runs import require

def report(data):
    out=summary(data["rows"])
    require(len(data["voice"])==16 and len(data["probes"])==36)
    out["controlled_voice"]=data["voice"]
    out["diagnostics"]=[{k:v for k,v in p.items() if k!="events"} for p in data["probes"]]
    return out

if __name__=="__main__":
    def read(kind):
        return json.loads(max(ROOT.glob(kind+"-*.json")).read_bytes())
    save(13,dict(rows=read("quality"),**read("probes")),
         ["v2v/"+f+".py" for f in ("quality","quality_report","upgrade","model_demo","probes","cascade","asr","whisper","mt","voice_validation")],
         "CPU paired development, whole and stride 4 s, single warm-up, separate Tiny perturbations seed 23")
