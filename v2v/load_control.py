"""Release repeated source clips on fixed deadlines, overlapping the previous tail."""
import time
from concurrent.futures import ThreadPoolExecutor
from .cascade import Stack,clips,routes,signal,millis
from .stress import admit
from .audit_runs import ROOT,atomic,encode,require,check,stats

def evaluate(rows):
    require(len(rows)==16)
    slips=[]
    delays=[]
    pending=0
    withheld=0
    for i,r in enumerate(rows):
        require(r["index"]==i and r["due"]==i*3840)
        require(r["start"]>=r["due"])
        slips.append(r["start"]-r["due"])
        if "row" not in r:
            withheld+=1
            continue
        result=r["row"]
        check(result)
        require(result["clock"] and result["frames"]==61440)
        plays=[e for e in result["events"] if e["kind"]=="playable"]
        ends=[e for e in result["events"] if e["kind"]=="drain"]
        if not plays or not ends:
            withheld+=1
            continue
        arrival=r["start"]+plays[0]["ms"]
        delays.append(arrival-r["due"])
        pending,ok=admit(pending,arrival,ends[0]["samples"]/22.05)
        withheld+=int(not ok)
    return dict(n=len(rows),start_slip=stats(slips),first_playable=stats(delays),
                deferred=withheld,virtual_tail=pending,finish=max(r["finish"] for r in rows),
                dropped=sum(r["row"]["queue"]["drops"] for r in rows if "row" in r))

def run():
    stack=Stack()
    try:
        item=clips()[0]
        audio=signal(item)
        require(len(audio)==61440)
        src=item["language"]
        dst=next(b for a,b in routes(stack.reg) if a==src)
        begin=millis()
        now=lambda:millis()-begin
        def replay(record):
            record["start"]=now()
            record["row"]=stack.run(audio,src,[dst],stride=2)
            record["finish"]=now()
        pending=[]
        rows=[]
        with ThreadPoolExecutor(2) as workers:
            for i in range(16):
                due=i*3840
                time.sleep(max(0,due-now())/1000)
                row=dict(index=i,due=due,start=now())
                rows.append(row)
                if sum(not job.done() for job in pending)==2:
                    row.update(error="busy",finish=now())
                else:
                    pending.append(workers.submit(replay,row))
            for job in pending:
                job.result(timeout=60)
        atomic(ROOT/"deadline.json",encode(rows))
        return evaluate(rows)
    finally:
        stack.close()

if __name__=="__main__":
    print(run())
