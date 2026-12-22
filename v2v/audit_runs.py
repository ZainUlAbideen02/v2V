"""Offline aggregate evidence. Raw rows never leave private storage."""
import json,sys,subprocess,platform
from pathlib import Path
from datetime import datetime,timezone
from collections import Counter
from .live import MANIFEST,errors,dev
from .mt import chrf
from .metrics import percentile
from .acquire import sha,encode,atomic
from .assets import PINS

ROOT=Path("private/overnight")

def require(ok):
    if not ok:
        raise ValueError("invalid evidence")

def stats(xs):
    return dict(n=len(xs),p50=percentile(xs,.5),p95=percentile(xs,.95),maximum=max(xs)) if xs else None

def check(r):
    events=r["events"]
    require(events and r["rate"] in (16000,48000) and r["frames"]>0 and r["queue"]["drops"]==0)
    last=0
    seen=set()
    parents=dict(shadow="mt",pcm="shadow",playable="pcm",drain="playable")
    for i,e in enumerate(events,1):
        require(i==e["id"] and 0<=e["parent"]<i and last<=e["ms"]<=r["elapsed"])
        require(0<=e["end"]<=r["frames"] and not e.get("delivery"))
        last=e["ms"]
        if "dst" in e:
            require(e["dst"] in r["targets"])
        if e["kind"] in parents:
            p=events[e["parent"]-1]
            key=(e["kind"],e["dst"])
            require(key not in seen and p["kind"]==parents[e["kind"]] and p["dst"]==e["dst"])
            seen.add(key)
        if e["kind"]=="drain":
            require(e["samples"]>0 and e["active"]>=0 and e["peak"]>0 and
                    abs(p["ms"]+e["samples"]*1000/22050-e["virtual_end"])<.001)
        if e["kind"]=="asr":
            require(e["text"].endswith(e["stable"]) or e["stable"] in e["text"])
        if e["kind"]=="mt":
            require(events[e["parent"]-1]["kind"]=="asr" and e["text"].strip())
    require(sum(e["kind"]=="input_end" for e in events)==1)

def score(rows):
    clips={r["id"]:r for r in dev("asr")}
    refs={(r["source_id"],r["alignment"],r["target_language"]):r for r in dev("speech_translation")}
    scores={}
    for mode in sorted({r["mode"] for r in rows}):
        group=[r for r in rows if r["mode"]==mode]
        pairs=[]
        counts=Counter()
        times={}
        def add(k,v):
            times.setdefault(k,[]).append(v)
        for r in group:
            check(r)
            clip=clips[r["key"]]
            require(clip["language"]==r["src"] and clip["audio"]["frames"]==r["frames"])
            events=r["events"]
            end=next(e["ms"] for e in events if e["kind"]=="input_end")
            asrs=[e for e in events if e["kind"]=="asr"]
            counts.update(errors(clip["transcript"],asrs[-1]["text"] if asrs else ""))
            counts["conflicts"]+=sum(e["conflict"] for e in asrs)
            counts["coalesced"]+=r["coalesced"]
            add("backlog",r["queue"]["backlog_ms"])
            add("service",r["elapsed"])
            add("asr_rtf",r["asr_ms"]*r["rate"]/1000/r["frames"])
            for dst in r["targets"]:
                ref=refs[clip["source_id"],clip["alignment"],dst]
                out=[e for e in events if e.get("dst")==dst]
                final=[e for e in out if e["kind"]=="mt" and e["final"]]
                pairs.append((final[-1]["text"] if final else "",ref["translation"]))
                counts["empty"]+=int(not final)
                counts.update(e["error"] for e in out if e["kind"]=="failure")
                for name,items in [("asr",[e for e in asrs if e["text"]]),
                    ("stable",[e for e in asrs if e["stable"]])]+[(k,[e for e in out if e["kind"]==k])
                    for k in ("mt","shadow","pcm","playable","drain")]:
                    if items:
                        t=items[0]["ms"]
                        add(name,t)
                        if r["clock"]:
                            counts["early_"+name]+=int(t<end)
                            if r["onset"] is not None:
                                add(name+"_from_onset",t-r["onset"])
                        if name=="drain":
                            e=items[0]
                            add("tts_rtf",e["active"]*22.05/e["samples"])
                            add("virtual_end_lag",e["virtual_end"]-end)
        scores[mode]=dict(clips=len(group),directions=len(pairs),counts=dict(counts),chrf=chrf(pairs),
                          wer=counts["word_edits"]/counts["words"],cer=counts["char_edits"]/counts["chars"],
                          distributions={k:stats(v) for k,v in times.items()})
    return scores

def aggregate(n,data):
    require(data)
    if n==6:
        return score(data)
    if n==7:
        from .timing import compare
        return compare(data)
    if n==8:
        from .stress import summary
        return summary(data)
    return dict(trials=len(data),results=data)

def save(n,data,files,kind):
    now=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    digest={f:sha(Path(f).read_bytes()) for f in files}
    result=aggregate(n,data)
    meta=dict(schema=1,run=now,phase=n,source=digest,manifest=MANIFEST,unit="ms",device="cpu",
              python=platform.python_version(),models={k:v["revision"] for k,v in PINS.items()},
              evidence=kind,base=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
              dirty=bool(subprocess.check_output(["git","status","--porcelain"])))
    raw=encode(dict(meta=meta,data=data))
    atomic(ROOT/f"{n}-{now}.json",raw)
    atomic(Path(f"reports/phase-{n}/summary.json"),encode(dict(meta=meta,result=result,raw=sha(raw))))
    print(n,now)

def verify(n):
    doc=json.loads(Path(f"reports/phase-{n}/summary.json").read_bytes())
    m=doc["meta"]
    require(m["schema"]==1 and m["phase"]==n and m["device"]=="cpu" and m["manifest"]==MANIFEST)
    for f,h in m["source"].items():
        require(sha(Path(f).read_bytes())==h)
    raw=(ROOT/f"{n}-{m['run']}.json").read_bytes()
    require(sha(raw)==doc["raw"])
    d=json.loads(raw)
    require(d["meta"]==m and aggregate(n,d["data"])==doc["result"])
    print("verified",n,m["run"])

if __name__=="__main__":
    for n in sys.argv[1:]:
        verify(int(n))
