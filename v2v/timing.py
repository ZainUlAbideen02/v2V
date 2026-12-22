"""Shadow-only release policies on identical recorded hypotheses."""
import json
from collections import defaultdict
import numpy as np
import regex
from .live import common, units
from .mt import risky
from .audit_runs import ROOT,save,stats,require
from .acquire import sha

POLICIES=("never","final","wait4","agreement","adaptive")

class Controller:
    def __init__(self,mode,src,dst):
        if mode not in POLICIES:
            raise ValueError("unknown policy")
        self.mode,self.src,self.dst=mode,src,dst
        self.fixed=self.previous=""
        self.done=self.conflict=False
        self.seq=0

    def push(self,source,target,covered,ms,final=False,debt=0):
        if self.done:
            raise ValueError("finished")
        self.seq+=1
        self.done=final
        agreed=common(self.previous,target)
        lost=len(units(self.previous))-len(units(agreed))
        self.conflict|=not target.startswith(self.fixed)
        self.previous=target
        action="REVISE" if lost else "WAIT"
        reason="budget_defer" if ms>=3000 else "context"
        new=""
        if self.conflict or self.mode=="never":
            reason="conflict" if self.conflict else "disabled"
        elif final:
            new=target
            reason="shadow_final"
        elif self.mode=="wait4" and covered>=4:
            new="".join(units(target)[:-4])
            reason="four_grapheme_hold"
        elif self.mode=="agreement":
            new=agreed
            reason="matching_prefix"
        elif self.mode=="adaptive" and covered>=12 and debt<500:
            if risky(source,self.src) or risky(target,self.dst):
                reason="critical_or_unassessed"
            elif not lost and len(units(agreed))>=8 and len(units(target))>len(units(agreed)):
                marks=list(regex.finditer(r"[.!。۔،,](?:\s|$)|[。！？]",agreed))
                if marks:
                    new=agreed[:marks[-1].end()]
                    reason="corroborated_clause"
        delta=new[len(self.fixed):] if new.startswith(self.fixed) else ""
        if delta.strip():
            action="COMMIT"
            self.fixed=new
        else:
            delta=""
        return dict(action="FINISH" if final else action,delta=delta,reason=reason,delivery=False,
                    erased=lost,seq=self.seq,conflict=self.conflict)

def toy():
    # Disjoint authored template families. Labels describe an artificial rule only.
    families=[["cloud","lake","garden"],["harbor","forest"],["bridge","river"]]
    def examples(names):
        for name in names:
            for length in range(1,7):
                for neg in (0,1):
                    for stable in (0,1):
                        text=("not " if neg else "")+(name+" ")*length
                        yield [1,len(text.split())/6,int("not " in text),stable],int(stable and not neg and length>=3)
    w=np.zeros(4)
    result=[]
    for i,names in enumerate(families):
        x,y=map(np.array,zip(*examples(names)))
        if not i:
            for _ in range(600):
                w-=.5*x.T@(1/(1+np.exp(-x@w))-y)/len(y)
        result.append(dict(n=len(y),correct=int(((x@w>=0)==y).sum())))
    return result

def compare(rows):
    groups=defaultdict(list)
    for row in rows:
        for mode in POLICIES:
            p=Controller(mode,row["src"],row["dst"])
            out=[p.push(*args) for args in row["history"]]
            first=next((args[3] for args,e in zip(row["history"],out) if e["delta"]),None)
            groups[row["kind"]+"/"+mode+"/"+row["src"]+"-"+row["dst"]].append(
                (first,any(e["delta"] for e in out[:-1]),p.conflict,sum(e["erased"] for e in out),
                 bool(p.fixed),sum(e["action"]=="WAIT" for e in out),sum(bool(e["erased"]) for e in out)))
    return dict(synthetic_logistic=toy(),groups={k:dict(n=len(v),first=stats([a[0] for a in v if a[0]!=None]),
                **dict(zip(["early","conflicts","erased","nonempty","waits","revisions"],
                           [sum(x) for x in list(zip(*v))[1:]]))) for k,v in groups.items()})

def histories():
    meta=json.loads(open("reports/phase-4/summary.json").read())
    raw=(ROOT.parent/"phase-4"/(meta["meta"]["run"]+".json")).read_bytes()
    require(sha(raw)==meta["trace_sha256"])
    for row in json.loads(raw)["records"]:
        kind,pair=row["group"].split("/")
        if kind not in ("agreement","replay"):
            continue
        history=[]
        for a,e in zip(row["arrivals"],row["events"][::2]):
            history.append([a["text"],e["text"],e["covered"],e["scheduled_ms"],False])
        history[-1][-1]=True
        yield dict(src=pair.split("-")[0],dst=pair.split("-")[1],kind=kind,history=history)

if __name__=="__main__":
    save(7,list(histories()),["v2v/timing.py"],"real stored development predictions and separate synthetic logistic")
