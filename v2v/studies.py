"""Immutable local experiments and compact public scorecards."""
from datetime import datetime,timezone
from importlib.metadata import version
import sys,json,platform
from pathlib import Path
from .acquire import encode,atomic,sha
from .assets import PINS
from .upgrade import REV
from .live import MANIFEST
from .audit_runs import require
ROOT=Path("private/phase-13-17")

def aggregate(n,data):
    if n==13:
        from .quality_report import report as summary
        return summary(data)
    if n==14:
        from .shadow import summary
        return summary(data)
    if n==16:
        from .matched import summary
        return summary(data)
    require(n in (15,17) and isinstance(data,list) and data)
    return dict(count=len(data),checks=data)

def save(n,data,files,method):
    now=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    meta=dict(version=1,phase=n,utc=now,unit="ms",device="cpu",manifest=MANIFEST,
              models=dict(small=REV,**{k:v["revision"] for k,v in PINS.items()}),
              python=platform.python_version(),packages={k:version(k) for k in
              ("numpy","ctranslate2","espeakng-loader","sentencepiece")},method=method,
              sources={p:sha(Path(p).read_bytes()) for p in files})
    result=aggregate(n,data)
    raw=encode(dict(meta=meta,data=data))
    atomic(ROOT/f"{now}.json",raw)
    doc=dict(meta=meta,result=result,sha256=sha(raw))
    dest=Path(f"reports/phase-{n}/summary.json")
    if dest.exists():
        dest=ROOT/f"{now}-summary.json"
    atomic(dest,encode(doc))
    print(now,dest)

def verify(n):
    doc=json.loads(Path(f"reports/phase-{n}/summary.json").read_bytes())
    m=doc["meta"]
    require(m["phase"]==n and m["version"]==1 and m["manifest"]==MANIFEST and m["unit"]=="ms")
    require(m["device"]=="cpu" and m["sources"])
    for p,h in m["sources"].items():
        require(sha(Path(p).read_bytes())==h)
    raw=(ROOT/(m["utc"]+".json")).read_bytes()
    require(sha(raw)==doc["sha256"])
    d=json.loads(raw)
    require(d["meta"]==m and aggregate(n,d["data"])==doc["result"])
    print("verified",n,m["utc"])

if __name__=="__main__":
    for n in sys.argv[1:]:
        verify(int(n))
