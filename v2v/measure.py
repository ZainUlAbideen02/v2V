"""Private, immutable runs. One monotonic clock in milliseconds per session."""
import json
import platform
import time
from datetime import datetime, timezone
from pathlib import Path
from importlib.metadata import version

import psutil
from .acquire import atomic, encode, sha
from .live import MANIFEST, inside

NUM = {"asr": 3, "mt": 4, "tts": 5}
COMMON = "assets.py artifacts.json codes.json live.py measure.py"
FILES = {"asr": "asr.py whisper.py recognition.py", "mt": "mt.py translation.py",
         "tts": "voice.py synthesis.py"}


def digest(stage):
    paths = [Path("v2v")/name for name in (COMMON+" "+FILES[stage]).split()]
    return sha(b"".join(p.name.encode()+b"\0"+p.read_bytes()+b"\0" for p in paths))


def millis():
    return time.monotonic_ns()/1e6


def save(stage, config, records, load_ms, warm_ms, quick=False):
    now = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    meta = dict(version=1, stage=stage, config=config, source=digest(stage), manifest=MANIFEST,
                run=now, quick=quick, unit="ms", load_ms=load_ms, warm_ms=warm_ms,
                rss_sample=psutil.Process().memory_info().rss, arch=platform.machine(),
                python=platform.python_version(), packages={k: version(k) for k in
                ("ctranslate2", "espeakng-loader", "sentencepiece", "regex", "numpy")})
    path = inside(Path("private"), f"phase-{NUM[stage]}/{now}.json")
    atomic(path, encode(dict(meta=meta, records=records)))
    print(json.dumps(dict(run=now, stage=stage, records=len(records), quick=quick)), flush=True)
    return path


def read(stage, run):
    path = inside(Path("private"), f"phase-{NUM[stage]}/{run}.json")
    data = json.loads(path.read_bytes())
    m = data["meta"]
    if (m["stage"] != stage or m["source"] != digest(stage) or m["manifest"] != MANIFEST
            or m["unit"] != "ms" or m["run"] != run or not data["records"]):
        raise ValueError("inconsistent trace")
    return data
