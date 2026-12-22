"""Verify a sustained run from the immutable line-oriented journal."""
from .stress import summary
from .audit_runs import ROOT,require,encode,sha,atomic
from pathlib import Path
import json,sys

def evaluate(path):
    raw=path.read_bytes()
    rows=[json.loads(line) for line in raw.splitlines()]
    prev=0
    for row in rows:
        require(prev<row["wall"] and row["stride"]==rows[0]["stride"])
        prev=row["wall"]
    return dict(result=summary(rows),journal=path.name,hash=sha(raw),stride=rows[0]["stride"],
                sources={n:sha(Path("v2v",n).read_bytes()) for n in ("cascade.py","stress.py")})

if __name__=="__main__":
    dest=Path("reports/phase-12/windows.json")
    if len(sys.argv)>1:
        data=evaluate(ROOT/Path(sys.argv[1]).name)
        atomic(dest,encode(data))
    doc=json.loads(dest.read_bytes())
    require(evaluate(ROOT/doc["journal"])==doc)
    print(doc["result"])
