"""Causal policy-only replay and private blank assessment materials."""
from collections import Counter,defaultdict
from pathlib import Path
import json,random,time
from .timing import Controller,histories,units,ROOT as OLD
from .shadow import annotations,Shadow,train
from .intent import Decision
from .audit_runs import require,stats
from .trials import ROOT,atomic,encode
from .live import dev


def policy():
    scores={}
    weights=train()[0]
    natural=list(histories())
    require(len(natural)==120)
    for kind,items in (("history",natural),("challenge",[r for r in annotations() if r["kind"]=="challenge"]),
                       ("benign",[r for r in annotations() if r["kind"]=="benign"])):
        for mode in ("final","agreement","wait4","adaptive","learned","candidate"):
            counts=Counter()
            reasons=Counter()
            times=[]
            for r in items:
                a,b=r["src"],r["dst"]
                p=(Decision(a,b) if mode=="candidate" else Shadow(a,b,weights) if mode=="learned"
                   else Controller(mode,a,b))
                events=[p.push(*entry) for entry in r["history"]]
                require(all(not e["delivery"] for e in events))
                reasons[events[-1]["reason"]]+=1
                issued="".join(e["delta"] for e in events)
                early="".join(e["delta"] for e in events[:-1])
                counts["n"]+=1
                counts["early"]+=bool(early)
                counts["deferred"]+=not issued
                counts["conflicts"]+=p.conflict
                if issued:
                    times.append(next(entry[3] for entry,e in zip(r["history"],events) if e["delta"]))
                if kind=="challenge" and not r["uncertain"]:
                    counts["assessed"]+=1
                    counts["forbidden"]+=bool(early or (issued and issued not in r["safe"]))
                if kind=="benign":
                    counts["scripted_useful"]+=early in r["safe"] and not p.conflict
            scores[kind+"/"+mode]=dict(**counts,reasons=dict(reasons),first=stats(times))
    variants=[" No wait."," No, wait."," No. Wait."," No! Wait."," No… wait."]
    for name in ("legacy","candidate"):
        emitted=0
        for suffix in variants:
            x,y="The door is open.","Cửa đang mở."
            p=Decision("en","vi") if name=="candidate" else Shadow("en","vi",weights)
            p.push(x,y,len(units(x)),1000)
            e=p.push(x+suffix,y+" Khoan đã.",len(units(x)),2000)
            emitted+=bool(e["delta"])
        scores[name+"_correction"]=dict(n=len(variants),emitted=emitted)
    return scores


def kit():
    # histories() verifies the pinned raw digest and emits the same filtered order.
    rows=list(histories())
    meta=json.loads(Path("reports/phase-4/summary.json").read_bytes())
    raw=json.loads((OLD.parent/"phase-4"/(meta["meta"]["run"]+".json")).read_bytes())
    records=[r for r in raw["records"] if r["group"].split("/")[0] in ("agreement","replay")]
    refs={r["id"]:r for t in ("mt","speech_translation") for r in dev(t)}
    groups=defaultdict(list)
    for row,rec in zip(rows,records,strict=True):
        ref=refs[rec["key"]]
        groups[ref["source_id"]].append((rec["key"],row))
    for row in annotations():
        groups["fixture/"+row["name"]].append(("authored",row))
    rng=random.Random(18)
    batches=list(groups.values())
    rng.shuffle(batches)
    key={}
    folder=ROOT/f"assessment-{time.time_ns()}"
    for i,group in enumerate(batches):
        rng.shuffle(group)
        for j,(source,row) in enumerate(group):
            code=f"{i:03d}-{j:02d}"
            key[code]=source
            blind=dict(id=code,source=row["src"],target=row["dst"],
                       revisions=[[x,y,t] for x,y,_,t,_ in row["history"]])
            atomic(folder/"stimuli"/(code+".json"),encode(blind))
    for reviewer in ("A","B"):
        forms=[dict(id=k,earliest_ms=None,source_graphemes=None,target_span=None,forbidden_reversal=None,
                    numbers=None,names=None,uncertain=None,notes=None) for k in key]
        rng.shuffle(forms)
        atomic(folder/f"blank-{reviewer}.json",encode(forms))
    atomic(folder/"coordinator.json",encode(key))
    print(folder.name,len(key),len(batches))

if __name__=="__main__":
    kit()
    for k,v in policy().items():
        if k.endswith(("candidate","learned","correction")):print(k,v)
