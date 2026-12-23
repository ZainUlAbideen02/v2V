"""Paced mixed-input deadlines. No wake lock. An interruption ends the trial."""
import argparse,time
from concurrent.futures import ThreadPoolExecutor
import psutil
from .cascade import clips,routes,millis,signal
from .conversation import run
from .profiles import Profiles
from .trials import journal
from .rehearse import FILES


def workload(stack,minutes):
    items=clips()
    groups={s:[c for c in items if c["language"]==s] for s in sorted({r["language"] for r in items})}
    # Alternate target queues, preserving every declared pilot direction.
    available=routes(stack.reg)
    destinations=sorted({b for a,b in available})
    queues=[[pair for pair in available if pair[1]==d] for d in destinations]
    legs=[q[i] for i in range(max(map(len,queues))) for q in queues if i<len(q)]
    due=i=0
    while due<minutes*60000:
        src,dst=legs[i%len(legs)]
        choices=groups[src]
        clip=choices[(i//len(legs)+i%len(legs))%len(choices)]
        yield i,due,clip,dst
        due+=clip["audio"]["frames"]/16
        i+=1


def trial(minutes,profile,retry=False):
    stack=Profiles(profile)
    try:
        log=journal("sustain",FILES+["v2v/sustain.py"],minutes=minutes,profile=profile,
                    cost=stack.cost,stride=2,retry=retry)
        proc=psutil.Process()
        wall=time.time()
        start=millis()
        def clocks():
            elapsed=millis()-start
            return dict(elapsed=elapsed,wall=(time.time()-wall)*1000,
                        rss=proc.memory_info().rss,cpu=sum(proc.cpu_times()[:2]))
        def replay(i,due,clip,dst,tail):
            data=dict(index=i,due=due,src=clip["language"],dst=dst,key=clip["id"],
                      start=millis()-start)
            try:
                data["row"]=run(stack,signal(clip),clip["language"],[dst],profile=profile,
                               origin=start+due,retry=retry,generation=i,tail={dst:tail})
            except (BufferError,RuntimeError,ValueError,TimeoutError) as exc:
                data["failure"]=type(exc).__name__
            return dict(data,**clocks())

        pending={}
        tails={}
        interrupted=False
        def collect(wait=False):
            nonlocal interrupted
            for d,future in list(pending.items()):
                if wait or future.done():
                    result=future.result(timeout=120)
                    log(**result)
                    if abs(result["elapsed"]-result["wall"])>2000:
                        interrupted=True
                    for e in result.get("row",{}).get("events",[]):
                        if e["kind"]=="consumed":
                            tails[d]=start+result["due"]+e["virtual_end"]
                    del pending[d]
        with ThreadPoolExecutor(2) as pool:
            for i,due,item,dst in workload(stack,minutes):
                time.sleep(max(0,due-(millis()-start))/1000)
                collect()
                state=clocks()
                if interrupted or abs(state["wall"]-state["elapsed"])>2000:
                    interrupted=True
                    break
                if len(pending)>=2 or dst in pending:
                    log(index=i,due=due,key=item["id"],src=item["language"],dst=dst,
                        start=state["elapsed"],failure="busy",**state)
                else:
                    pending[dst]=pool.submit(replay,i,due,item,dst,tails.get(dst,0))
                if i%8==0:print(i,due,flush=True)
            collect(True)
        state=clocks()
        interrupted|=abs(state["wall"]-state["elapsed"])>2000
        log(interrupted=interrupted,**state)
        print("interrupted" if interrupted else "finished",state["elapsed"],state["wall"])
    finally:
        stack.close()


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--minutes",type=int,choices=[1,5,15,30],default=1)
    p.add_argument("--profile",choices=["tiny","small"],default="tiny")
    p.add_argument("--retry",action="store_true")
    trial(**vars(p.parse_args()))
