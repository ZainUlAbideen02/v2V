"""Repeat prior failed requests without references or weaker generation guards."""
from collections import Counter
import json
from .cascade import Translator,CheckedModel
from .audit_runs import ROOT,require,sha,encode,atomic
from pathlib import Path

def run():
    doc=json.loads(Path("reports/phase-4/summary.json").read_bytes())
    raw=(ROOT.parent/"phase-4"/(doc["meta"]["run"]+".json")).read_bytes()
    require(sha(raw)==doc["trace_sha256"])
    model=Translator()
    model.model=CheckedModel(model.model)
    counts=Counter()
    try:
        for r in json.loads(raw)["records"]:
            if not r["metrics"]["failures"]:
                continue
            last=""
            for a,e in zip(r["arrivals"],r["events"][::2]):
                x=a["text"]
                if x.strip() and x!=last and not e["text"]:
                    try:
                        model(x,*r["group"].split("/")[1].split("-"))
                        counts["recovered"]+=1
                    except ValueError as exc:
                        label=str(exc)
                        counts[label if label in {"prefix","cap","empty"} else "other"]+=1
                last=x
        require(sum(counts.values())==21)
        print(counts)
        atomic(ROOT/"classified.json",encode(counts))
    finally:
        model.close()

if __name__=="__main__":
    run()
