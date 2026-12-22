"""Paired evaluation of sealed development predictions. No live references."""
from .audit_runs import ROOT,score,stats,require
from .acquire import encode,sha,atomic
from pathlib import Path
import json,sys

def compare(batch,demo):
    require(len(batch)==60 and len({r["key"] for r in batch})==30)
    for mode in ("whole","incremental"):
        group=[r for r in batch if r["mode"]==mode]
        require(len({r["key"] for r in group})==30)
        require(all(len(set(r["targets"]))==2 and not r["clock"] for r in group))
    require(demo and all(r["clock"] for r in demo))
    return dict(offline=score(batch),paced=score(demo),safe_replay=dict(eligible=0,withheld=60))

def report(paths=None):
    path=Path("reports/phase-8/paired.json")
    if paths:
        data=[json.loads((ROOT/p).read_bytes()) for p in paths]
        result=compare(*data)
        atomic(path,encode(dict(files={p:sha((ROOT/p).read_bytes()) for p in paths},
            order=paths,source=sha(Path("v2v/cascade.py").read_bytes()),result=result)))
    doc=json.loads(path.read_bytes())
    require(doc["source"]==sha(Path("v2v/cascade.py").read_bytes()))
    for p,h in doc["files"].items():
        require(sha((ROOT/p).read_bytes())==h)
    require(doc["result"]==compare(*(json.loads((ROOT/p).read_bytes()) for p in doc["order"])))
    print("verified paired development predictions")
if __name__=="__main__":
    report(sys.argv[1:] or None)
