"""Absolute paced deadlines across repeated trials. Silent debt model."""
import argparse,time,json
from pathlib import Path
import psutil
from .cascade import Stack,clips,signal,routes,millis
from .audit_runs import ROOT,save,stats,require,check
from .acquire import atomic,encode

def admit(tail,arrival,duration,limit=1500):
    debt=max(0,tail-arrival)
    if debt>limit:
        return tail,False
    return max(tail,arrival)+duration,True

def summary(rows):
    for r in rows:
        check(r)
        require(r["clock"] and r["delay"]>=0)
    windows={}
    for minute in (1,5,15,30):
        if rows[-1]["wall"]<60000*minute:
            continue
        x=[r for r in rows if r["scheduled"]<60000*minute]
        windows[str(minute)]=dict(n=len(x),rss=x[-1]["rss"],debt=stats([r["debt"] for r in x]),
            slip=stats([r["delay"] for r in x]),deferred=sum(r["deferred"] for r in x))
    return dict(n=len(rows),wall=rows[-1]["wall"],load=rows[0]["load"],warm=rows[0]["warm"],
        rss_delta=rows[-1]["rss"]-rows[0]["rss"],windows=windows,
        playable=stats([e["ms"] for r in rows for e in r["events"] if e["kind"]=="playable"]),
        frames=sum(r["frames"] for r in rows),early=sum(e["ms"]<r["frames"]/16
        for r in rows for e in r["events"] if e["kind"]=="playable"),
        debt=stats([r["debt"] for r in rows]),backlog=stats([r["queue"]["backlog_ms"] for r in rows]),
        dropped=sum(r["queue"]["drops"] for r in rows),deferred=sum(r["deferred"] for r in rows))

def run(minutes,stride):
    stack=Stack()
    log=ROOT/f"stress-{time.time_ns()}.jsonl"
    try:
        item=clips()[0]
        src=item["language"]
        dst=next(b for a,b in routes(stack.reg) if a==src)
        audio=signal(item)
        origin=millis()
        rows=[]
        tail=scheduled=0
        with log.open("x") as f:
            while millis()-origin<minutes*60000:
                start=millis()-origin
                row=stack.run(audio,src,[dst],stride=stride)
                play=next((e for e in row["events"] if e["kind"]=="playable"),None)
                drain=next((e for e in row["events"] if e["kind"]=="drain"),None)
                accepted=False
                if drain:
                    tail,accepted=admit(tail,start+play["ms"],drain["samples"]/22.05)
                wall=millis()-origin
                row.update(load=stack.load,warm=stack.warm,scheduled=scheduled,delay=max(0,start-scheduled),
                    wall=wall,rss=psutil.Process().memory_info().rss,deferred=int(not accepted),
                    debt=max(0,tail-wall),stride=stride,key=item["id"])
                rows.append(row)
                f.write(json.dumps(row)+"\n")
                f.flush()
                if len(rows)%10==0:
                    print(len(rows),round(wall),flush=True)
                scheduled+=len(audio)/16
        print(log.name,summary(rows))
        if minutes==1:
            save(8,rows,["v2v/stress.py","v2v/cascade.py"],"paced sequential repeated clip, virtual listener")
    finally:
        stack.close()

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--minutes",type=int,choices=[1,5,15,30],default=1)
    p.add_argument("--stride",type=int,choices=[2,4],default=2)
    args=p.parse_args()
    run(args.minutes,args.stride)
