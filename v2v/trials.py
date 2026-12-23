"""Immutable Phase 18 journals. Never append to an earlier measurement."""
from importlib.metadata import version
from pathlib import Path
import time, subprocess, json, platform
from .acquire import encode, sha, atomic
from .live import MANIFEST
from .assets import PINS
from .upgrade import REV

ROOT=Path("private/phase-18")
REPORT=Path("reports/phase-18")

def journal(kind,files,**settings):
    ROOT.mkdir(exist_ok=True,parents=True)
    stamp=time.time_ns()
    path=ROOT/f"{kind}-{stamp}.jsonl"
    meta=dict(kind=kind,stamp=stamp,version=1,manifest=MANIFEST,settings=settings,
              git=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
              sources={p:sha(Path(p).read_bytes()) for p in files},
              packages={k:version(k) for k in ("numpy","ctranslate2","sentencepiece","espeakng-loader","regex")},
              models=dict(small=REV,**{k:p["revision"] for k,p in PINS.items()}),
              device=platform.machine()+" CPU",python=platform.python_version())
    print(path.name,flush=True)
    with path.open("xb") as f:
        f.write(encode(meta))
    def write(**data):
        with path.open("ab") as f:
            f.write(encode(data))
    return write
