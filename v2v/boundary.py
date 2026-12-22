"""Exploratory second-pass policy over original probes, never frozen test data."""
import json
from pathlib import Path

from .acquire import atomic, encode, sha
from .live import units
from .mt import Policy, risky
from .continuation import PROMPTS


class Boundary(Policy):
    """Hold punctuation when a complete prefix becomes a continuing clause."""
    def push(self, source, target, end, covered, final=False, complete=True):
        earlier = self.previous
        prior = self.last_source
        result = super().push(source,target,end,covered,final,complete)
        if final or self.fixed or not earlier or not complete or self.conflicted:
            return result
        stem = earlier.rstrip(".۔。")
        prefix = "".join(units(source)[:covered])
        if (stem != earlier and len(units(stem))>=8 and len(units(prior))>=12
                and prior.endswith((".", "۔", "。")) and prefix.startswith(prior+" ")
                and target.startswith((stem+", ",stem+"، "))
                and not risky(source,self.src) and not risky(target,self.lang)):
            self.fixed = stem
            self.last_arrival = end
            result.append(self.emit("commit",end,text=stem,span=f"{self.stream}/{self.generation}/{self.seq+1}",
                                    stable=len(units(stem)),reason="hold_changed_punctuation"))
            result[-1]["covered"] = covered
        return result


def run():
    root = Path("reports/phase-4")
    meta = json.loads((root/"continuation.json").read_bytes())
    raw = (Path("private/phase-4")/f"extra-{meta['run']}.json").read_bytes()
    if sha(raw)!=meta["sha256"]:
        raise ValueError("invalid source")
    traces = []
    for i,trial in enumerate(json.loads(raw)):
        src, *clauses = PROMPTS[i//2]
        if src!=trial["source"]:
            raise ValueError("unknown probe")
        p = Boundary(f"variant-{i}",src,trial["target"],"agreement")
        out = []
        hypotheses = [e for e in trial["events"] if e["kind"] in ("tentative","revise")]
        for k,e in enumerate(hypotheses):
            text = " ".join(clauses[:k+1])
            out.extend(p.push(text,e["text"],e["source_end"],len(units(text)),k==2))
        traces.append(dict(early=any(e["kind"]=="commit" and e["source_end"]<6000 for e in out),
                           conflict=p.conflicted, events=out))
    payload = encode(traces)
    atomic(Path("private/phase-4")/f"boundary-{sha(payload)}.json",payload)
    report = dict(sha256=sha(payload),parent=meta["sha256"],attempts=len(traces),
                  early=sum(t["early"] for t in traces),conflicts=sum(t["conflict"] for t in traces))
    atomic(root/"boundary.json",encode(report))
    print(json.dumps(report))


if __name__=="__main__":
    run()
