"""Offline reviewer assignment generator. No media access or contact."""
import random,time
from .studies import require,ROOT
from .synthesis import FIXTURES
from .acquire import encode,atomic

def validate(items):
    groups={}
    seen=set()
    for r in items:
        require(r["split"] in ("train","validation","evaluation") and r["id"] not in seen)
        require(r["consent"] is True and r["license"] and r["provenance"] and r["delete_by"])
        seen.add(r["id"])
        for field in ("source","speaker","family","content_hash"):
            key=(field,r[field])
            require(r[field] and groups.setdefault(key,r["split"])==r["split"])
    require(seen)

def kit(seed):
    rng=random.Random(seed)
    rows=[(language,i,rate) for language,phrases in FIXTURES.items()
          for i in range(len(phrases)) for rate in (175,185)]
    rng.shuffle(rows)
    key={f"item-{i+1:03d}":item for i,item in enumerate(rows)}
    forms=[dict(id=k,language=v[0],transcription=None,naturalness=None,critical_error=None,
                understood_ms=None,uncertain=None) for k,v in key.items()]
    return key,forms

if __name__=="__main__":
    key,forms=kit(23)
    path=ROOT/f"kit-{time.time_ns()}"
    atomic(path/"coordinator.json",encode(key))
    atomic(path/"blank.json",encode(forms))
    print(path,len(forms))
