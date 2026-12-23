"""Independent checks against original trial logs and public time series."""
import json,statistics
from .studies import ROOT,require,sha
from .cascade import clips,signal

def verify():
    public=json.load(open("reports/phase-16/summary.json"))
    raw=json.loads((ROOT/(public["meta"]["utc"]+".json")).read_bytes())["data"]
    digest=sha(signal(clips()[0]).tobytes())
    texts=set()
    for trial in raw:
        mode,stamp=trial["mode"],trial["stamp"]
        r,=[v for v in public["result"].values() if v["stamp"]==stamp]
        records=sorted([json.loads(line) for line in (ROOT/f"{mode}-{stamp}.jsonl").read_bytes().splitlines()
                        if line.strip()],key=lambda x:x["index"])
        require(records==trial["rows"] and trial["digest"]==digest)
        for i,item in enumerate(records):
            require(item["due"]==3840*i and item["index"]==i)
            if "row" in item:
                row=item["row"]
                require(row["rate"]==16000 and row["frames"]==61440 and not row["queue"]["drops"])
                require(all(not e.get("delivery") for e in row["events"]))
                for e in row["events"]:
                    if e["kind"]=="mt" and e["final"]:texts.add(e["text"])
        for minutes,window in r["windows"].items():
            selection=[x for x in records if x["due"]<int(minutes)*60000]
            require(len(selection)==window["n"]==window["admitted"]+window["deferred"])
            require(all(abs(x["finish"]-x["wall"])<=2000 for x in selection))
            plays=[]
            tail=0
            count=0
            for x in selection:
                events=x.get("row",{}).get("events",[])
                for e in events:
                    if e["kind"]=="drain":
                        play=events[e["parent"]-1]
                        require(play["kind"]=="playable")
                        plays.append((x["start"]+play["ms"],x["index"],e["samples"]))
            delays=[]
            for arrival,i,n in sorted(plays):
                point=window["series"][i]
                debt=max(0,tail-arrival)
                delays.append(arrival-i*3840)
                require(point["debt"]==round(debt) and point["play"]==round(delays[-1]))
                require(point["accepted"]==(debt<=1500))
                if debt<=1500:
                    count+=1
                    tail=max(tail,arrival)+n*1000/22050
            require(count==window["admitted"] and abs(tail-window["virtual_drain"])<.01)
            if delays:
                stats=window["stages"]["playable"]
                require(stats["n"]==len(delays) and abs(statistics.median(delays)-stats["p50"])<.01)
            print(mode,minutes,len(selection),count)
    print("distinct final hypotheses",len(texts))

if __name__=="__main__":verify()
