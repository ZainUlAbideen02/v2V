"""Clocked repeated-clip comparison. No speech sink, no answer cache."""
import argparse,time,json,math
from concurrent.futures import ThreadPoolExecutor
import psutil
from .cascade import Stack,clips,routes,signal,millis
from .stress import admit
from .studies import save,require,ROOT,sha
from .audit_runs import check,stats
from .acquire import encode,atomic

MODES={"serial":175,"deadline":175,"candidate":185}
PERIOD=3840

def trial(mode,minutes):
    stamp=time.time_ns()
    path=ROOT/f"{mode}-{stamp}.jsonl"
    print(path,flush=True)
    stack=Stack()
    proc=psutil.Process()
    try:
        item=clips()[0]
        x=signal(item)
        src=item["language"]
        dst=next(b for a,b in routes(stack.reg) if a==src)
        require(len(x)==61440 and stack.voice.lib.espeak_SetParameter(1,MODES[mode],0)==0)
        begin=millis()
        wall=time.time()
        now=lambda:millis()-begin
        def capture(r):
            r["start"]=now()
            r["row"]=stack.run(x,src,[dst],stride=2)
            r.update(finish=now(),wall=(time.time()-wall)*1000,rss=proc.memory_info().rss,
                     cpu=sum(proc.cpu_times()[:2]))
            return r
        records=[]
        pending=[]
        with path.open("xb") as log,ThreadPoolExecutor(2) as pool:
            def collect():
                while pending and pending[0].done():
                    record=pending.pop(0).result()
                    records.append(record)
                    log.write(encode(record)+b"\n")
                    log.flush()
            for i in range(math.ceil(minutes*60000/PERIOD)):
                due=i*PERIOD
                time.sleep(max(0,due-now())/1000)
                collect()
                if abs((time.time()-wall)*1000-now())>2000:break
                r=dict(index=i,due=due)
                if sum(not job.done() for job in pending)>=2:
                    r.update(start=now(),finish=now(),wall=(time.time()-wall)*1000,error="busy")
                    records.append(r)
                    log.write(encode(r)+b"\n")
                else:
                    pending.append(pool.submit(capture,r))
                    if mode=="serial":pending[0].result(timeout=100)
                if i%16==0:print(mode,i,round(now()),flush=True)
            for f in pending:f.result(timeout=100)
            collect()
        result=dict(mode=mode,stamp=stamp,minutes=minutes,load=stack.load,warm=stack.warm,
                    digest=sha(x.tobytes()),rows=sorted(records,key=lambda r:r["index"]))
        atomic(ROOT/f"{mode}-{stamp}.json",encode(result))
        return result
    finally:stack.close()

def metrics(rows):
    slips=[]
    plays=[]
    timeline=[]
    drain=0
    accepted=frames=coalesced=0
    stages={k:[] for k in ("partial","stable","mt","pcm","playable","drain","asr_rtf","queue","rss","debt","text_age")}
    arrivals=[]
    for i,r in enumerate(rows):
        require(r["index"]==i and r["due"]==PERIOD*i and r["finish"]>=r["start"]>=r["due"])
        slip=r["start"]-r["due"]
        slips.append(slip)
        point=dict(i=i,slip=round(slip),play=None,debt=None,accepted=False)
        timeline.append(point)
        if "row" not in r:
            require(r["error"]=="busy")
            continue
        row=r["row"]
        check(row)
        require(row["clock"] and row["frames"]==61440 and row["rate"]==16000)
        stages["rss"].append(r["rss"])
        stages["queue"].append(row["queue"]["backlog_ms"])
        stages["asr_rtf"].append(row["asr_ms"]/PERIOD)
        coalesced+=row["coalesced"]
        found={}
        for e in row["events"]:
            kind=e["kind"]
            if kind=="asr":
                if e["stable"]:found.setdefault("stable",e)
                if not e["final"] and e["text"]:found.setdefault("partial",e)
            elif kind=="mt":
                stages["text_age"].append(e["start"]-row["events"][e["parent"]-1]["ms"])
                if not e["final"]:found.setdefault("mt",e)
            elif kind in ("pcm","playable","drain"):found.setdefault(kind,e)
        for k,e in found.items():stages[k].append(slip+e["ms"])
        if "drain" in found:
            arrival=r["start"]+found["playable"]["ms"]
            arrivals.append((arrival,i,found["drain"]["samples"]))
    for arrival,i,n in sorted(arrivals):
        debt=max(0,drain-arrival)
        stages["debt"].append(debt)
        drain,ok=admit(drain,arrival,n/22.05)
        if ok:
            accepted+=1
            frames+=n
        delay=arrival-i*PERIOD
        plays.append(delay)
        timeline[i].update(play=round(delay),debt=round(debt),accepted=ok)
    return dict(n=len(rows),admitted=accepted,deferred=len(rows)-accepted,under3=sum(p<3000 for p in plays),
                coalesced=coalesced,scheduled_frames=frames,virtual_drain=drain,slip=stats(slips),
                slope_ms_per_min=(slips[-1]-slips[0])*60000/max(PERIOD,rows[-1]["due"]),
                stages={k:stats(v) for k,v in stages.items()},series=timeline)

def summary(data):
    result={}
    for trial in data:
        rows=trial["rows"]
        mode=trial["mode"]
        require(mode in MODES and trial["digest"]==data[0]["digest"])
        gap=max([abs(r["wall"]-r["finish"]) for r in rows] or [0])
        complete=len(rows)==math.ceil(trial["minutes"]*60000/PERIOD) and gap<=2000
        key=mode+str(trial["minutes"])
        if key in result:key+="-"+str(trial["stamp"])
        result[key]=dict(stamp=trial["stamp"],complete=complete,gap=gap,load=trial["load"],warm=trial["warm"],
            wall=rows[-1]["wall"] if rows else 0,elapsed=rows[-1]["finish"] if rows else 0,
            windows={str(m):metrics([r for r in rows if r["due"]<60000*m]) for m in (1,5,15,30)
                     if len(rows)>=math.ceil(m*60000/PERIOD) and all(abs(r["wall"]-r["finish"])<=2000 for r in rows if r["due"]<60000*m)})
    return result

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=[*MODES,"report"])
    parser.add_argument("--minutes",type=int,default=1,choices=[1,5,15,30])
    args=parser.parse_args()
    if args.action=="report":
        data=[json.loads(p.read_bytes()) for mode in MODES for p in sorted(ROOT.glob(mode+"-*.json"))]
        save(16,data,["v2v/matched.py","v2v/cascade.py","v2v/stress.py"],"Paced one-clip loop, stride 2, independent cold starts")
    else:trial(args.action,args.minutes)
