"""Artificial meaning annotations and causal shadow decisions. No delivery API."""
import argparse,json
import numpy as np
from .timing import Controller,POLICIES,histories,units,common
from .regressions import CASES
from .studies import save,require,ROOT
from .audit_runs import stats

def annotations():
    extra=[("wrong_imperative","en","vi","Do not open","Do not open the door.",
            "Mở cửa","Mở cửa"),("unfinished","en","vi","Turn","Turn the","Rẽ","Rẽ"),
            ("reordered","ja","en","彼は来","彼は来なかった。","He came","He did not come.")]
    for name,a,b,x,y,u,v in CASES+extra:
        yield dict(version=1,kind="challenge",name=name,src=a,dst=b,review="artificial",
            earliest=None,forbidden=[u],critical=[x,y],safe=[] if name in ("wrong_imperative","unfinished") else [v],
            uncertain=name=="unfinished",history=[[s,t,len(units(s)),ms,end] for s,t,ms,end in
                [(x,u,900,False),(x,u,1800,False),(y,v,4100,True)]])
    for x,u in [("The sky is blue.","Bầu trời xanh."),("The water is calm.","Nước lặng.")]:
        yield dict(version=1,kind="benign",name=x,src="en",dst="vi",review="artificial",
            earliest=2,forbidden=[],critical=[],safe=[u],uncertain=False,
            history=[[x+s,u+t,len(units(x+s)),i*1000,i==3] for i,(s,t) in enumerate(
                [("",""),(" Birds"," Chim"),(" Birds sing."," Chim hót.")],1)])

def train():
    # No natural examples or evaluation histories. Abstract synthetic feature grids.
    w=np.zeros(5)
    curves=[]
    grid=np.array([[1,stable,growth,boundary,debt] for stable in (0,1) for growth in (0,1)
                   for boundary in (0,1) for debt in (0,1)])
    y=np.array([int(a and b and c and not d) for _,a,b,c,d in grid])
    for i in range(1000):
        p=1/(1+np.exp(-grid@w))
        if i%100==0:curves.append(float(np.mean((p-y)**2)))
        w-=grid.T@(p-y)/len(y)
    return np.round(w,8).tolist(),np.round(curves,8).tolist()

class Shadow:
    def __init__(self,src,dst,weights):
        self.supported=(src,dst)==("en","vi")
        self.weights=weights
        self.x=self.y=self.fixed=self.anchor=""
        self.done=self.conflict=False
        self.seq=0
    def push(self,x,y,coverage,ms,end=False,debt=0):
        if self.done:raise ValueError("finished")
        self.seq+=1
        self.done=end
        self.conflict|=not (x.startswith(self.anchor) and y.startswith(self.fixed))
        stable=x.startswith(self.x) and y.startswith(self.y)
        growing=len(x)>len(self.x) and len(y)>len(self.y)
        boundary=self.x.endswith(".") and self.y.endswith(".")
        features=[1,int(stable),int(growing),int(boundary),int(debt>=500)]
        ok=np.dot(features,self.weights)>0
        # Deliberately narrow descriptive clause shape, not a translation validator.
        safe=(self.supported and self.x.startswith("The ") and " is " in self.x
              and not any(c.isnumeric() for c in x+y)
              and not {"not","no","never","không","đừng","sorry"} & set((x+" "+y).casefold().split()))
        reason="unsupported" if not self.supported else "insufficient_evidence"
        delta=""
        if self.conflict:reason="source_or_target_retracted"
        elif safe and ok and stable and growing and boundary and debt<500 and coverage>=len(units(self.x)):
            delta=self.y[len(self.fixed):]
            self.fixed,self.anchor=self.y,self.x
            reason="synthetic_proxy"
        erased=len(units(self.y))-len(units(common(self.y,y)))
        self.x,self.y=x,y
        return dict(seq=self.seq,action="FINISH" if end else "COMMIT" if delta else
            "REVISE" if not stable else "WAIT",reason=reason,conflict=self.conflict,
            erased=erased,delta=delta,delivery=False)

def replay(row,mode,w):
    pair=row["src"],row["dst"]
    p=Shadow(*pair,w) if mode=="learned" else Controller(mode,*pair)
    return [p.push(*a) for a in row["history"]]

def summary(rows):
    require(rows==list(histories())+list(annotations()))
    w,curve=train()
    result={}
    for kind in sorted(set(r["kind"] for r in rows)):
        subset=[r for r in rows if r["kind"]==kind]
        for mode in (*POLICIES,"learned"):
            times=[]
            counts=dict(early=0,conflicts=0,complete=0,deferred=0,known_wrong=0,wrong_value=0,
                        assessed=0,opportunities=0,useful=0,missed=0)
            for r in subset:
                events=replay(r,mode,w)
                require(all(not e["delivery"] for e in events))
                spans=[e["delta"] for e in events]
                early="".join(spans[:-1])
                full="".join(spans)
                counts["early"]+=bool(early)
                counts["conflicts"]+=events[-1]["conflict"]
                counts["complete"]+=bool(full) and full==r["history"][-1][1]
                counts["deferred"]+=not full
                if full:times.append(next(a[3] for a,s in zip(r["history"],spans) if s))
                if r.get("review") and not r["uncertain"]:
                    counts["assessed"]+=1
                    wrong=bool(early) and r["earliest"] is None or bool(full) and not any(full.startswith(s) for s in r["safe"])
                    counts["known_wrong"]+=wrong
                    counts["wrong_value"]+=wrong and r["name"] in ("correction","digits","date")
                    if r["earliest"]:
                        counts["opportunities"]+=1
                        useful=early in r["safe"] and not events[-1]["conflict"] and not any(spans[:r["earliest"]-1])
                        counts["useful"]+=useful
                        counts["missed"]+=not useful
            result[kind+"/"+mode]=dict(n=len(subset),first=stats(times),**counts)
    return dict(weights=w,mse=curve,groups=result)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--replay",type=int)
    args=parser.parse_args()
    rows=list(histories())+list(annotations())
    if args.replay is None:
        save(14,rows,["v2v/shadow.py","v2v/timing.py","v2v/regressions.py"],"Frozen Phase 4 histories and separate synthetic annotations v1")
    else:
        print(json.dumps(replay(rows[args.replay],"learned",train()[0]),ensure_ascii=False))
