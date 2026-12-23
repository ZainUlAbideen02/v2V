"""Recompute development scores and audit private silent conversation journals."""
from collections import Counter,defaultdict
from functools import lru_cache
import math
from .audit_runs import require,stats,check
from .live import dev,errors,edits,units
from .mt import chrf
from .voice import voices,RATE


@lru_cache
def refs(task):
    return {r["id"]:r for r in dev(task)}


def recognition(items):
    counts=Counter()
    first=[]
    stable=[]
    elapsed=[]
    seconds=0
    for key,r in items:
        ref=refs("asr")[key]
        text=r["text"]
        gold=ref["transcript"]
        counts.update(errors(gold,text))
        counts.update(raw_words=len(gold.split()),raw_chars=len(gold),
                      raw_word_edits=edits(gold.split(),text.split()),raw_char_edits=edits(gold,text),
                      blank=not text,recognized_words=len(text.split()))
        events=r["events"]
        require(events[-1]["kind"]=="finish" and r["elapsed"]>=0)
        require(all(a["ms"]<=b["ms"] and a["source_end"]<=b["source_end"]
                    for a,b in zip(events,events[1:])))
        require(text==" ".join(e["text"] for e in events if e["kind"]=="asr_final").strip())
        counts["revisions"]+=max(e["revision"] for e in events)
        counts["conflicts"]+=sum(e.get("conflict",False) for e in events)
        for out,f in ((first,lambda e:e["kind"]=="asr_partial" and e["text"]),
                      (stable,lambda e:e.get("stable_text"))):
            hits=[e["ms"] for e in events if f(e)]
            if hits:out.append(hits[0])
        seconds+=ref["audio"]["frames"]/16000
        elapsed.append(r["elapsed"])
    return dict(n=len(items),**counts,wer=counts["word_edits"]/counts["words"],
                cer=counts["char_edits"]/counts["chars"],rtf=sum(elapsed)/(seconds*1000),
                first=stats(first),stable=stats(stable),elapsed=stats(elapsed))


def translation(items):
    pairs=[]
    greedy=[]
    counts=Counter()
    attempts=[]
    costs=[]
    for m in items:
        ref=refs("speech_translation")[m["key"]]
        require(len(m["attempts"])<=2 and (len(m["attempts"])!=2 or m["cap"]))
        pairs.append((m["text"],ref["translation"]))
        greedy.append(("" if m["cap"] else m["text"],ref["translation"]))
        counts.update(caps=m["cap"],repeated=m["repeated"],blank=not m["text"],
                      greedy_blank=m["cap"] or not m["text"])
        if len(m["attempts"])==2:attempts.append(m["attempts"][1])
        costs.append(m["elapsed"])
    return dict(n=len(items),greedy=chrf(greedy),retry=chrf(pairs),**counts,
                retry_cost=stats(attempts),elapsed=stats(costs))


def paired(rows):
    asr=defaultdict(list)
    mt=defaultdict(list)
    controls={}
    seen=set()
    for r in rows:
        key=r["key"]
        ref=refs("asr")[key]
        require(r["src"]==ref["language"])
        if "control" in r:
            name=f'{r["src"]}/{r["control"]}/{int(r["calibrated"])}'
            require(name not in controls)
            a=r["asr"]
            values=dict(recognized_words=len(a["text"].split()),active=bool(a["events"][:-1]),ms=a["elapsed"])
            if r["control"] not in ("silence","noise_only"):
                values.update(errors(ref["transcript"],a["text"]))
            controls[name]=values
            continue
        profile=r["profile"]
        require((profile,key) not in seen)
        seen.add((profile,key))
        for tag in (r["src"],"all"):asr[profile+"/"+tag].append((key,r["asr"]))
        for m in r["mt"]:
            t=refs("speech_translation")[m["key"]]
            require((profile,m["key"]) not in seen and m["dst"]==t["target_language"])
            seen.add((profile,m["key"]))
            require(all(ref[k]==t[k] for k in ("source_id","alignment","language")))
            for tag in (r["src"]+"-"+m["dst"],"all"):mt[profile+"/"+tag].append(m)
    require(len(controls)==30 and len(seen)==180 and all(
        len(asr[p+"/all"])==30 and len(mt[p+"/all"])==60 for p in ("tiny","small")))
    return dict(asr={k:recognition(v) for k,v in asr.items()},
                mt={k:translation(v) for k,v in mt.items()},controls=controls)


@lru_cache
def inventory():
    return voices()


def trace(row):
    events=row["events"]
    last=0
    origins={}
    offsets=Counter()
    spans=defaultdict(lambda:(0,0))
    terminals=set()
    admitted=set()
    parents=dict(mt="asr",decision="mt",pcm="decision",playable="pcm",consumed="playable")
    require(row["queue"]["released"]==row["frames"] and not row["queue"]["rejected"])
    require(row["queue"]["high"]<=400 and row["queue"]["pending"]<=1)
    require(sum(e["kind"]=="input_end" for e in events)==1)
    for i,e in enumerate(events,1):
        k=e["kind"]
        require(e["delivery"] is False and e["id"]==i and 0<=e["parent"]<i)
        require(all(e[a]==row[a] for a in ("src","uid","generation","speaker","profile")))
        require(last<=e["ms"]<=row["elapsed"] and 0<=e["end"]<=e["released"]<=row["frames"])
        require(e["ms"]+.5>=e["end"]/16)
        last=e["ms"]
        d=e.get("dst")
        if d:require(d in row["targets"])
        if k in parents:
            p=events[e["parent"]-1]
            require(p["kind"]==parents[k] and p["end"]==e["end"] and p.get("dst",d)==d)
        if k=="mt":
            require(e["text"].strip() and len(e["attempts"])<=2)
            if e.get("clause"):
                require(not e["final"] and p["stable"].startswith(e["clause"]))
        if k=="decision":
            require(bool(e["delta"])==e["eligible"])
            if e["eligible"]:
                require(not e["diagnostic"] and not e["conflict"])
                a,b=spans[d]
                require((a,b)==(e["source_start"],e["target_start"]))
                require(e["source_end"]>a and e["target_end"]==b+len(units(e["delta"])))
                require("".join(units(p["text"])[b:e["target_end"]])==e["delta"])
                asr=events[p["parent"]-1]
                require(e["source_end"]<=len(units(asr["stable"])))
                if e["reason"]=="stable_clause":
                    require(e["delta"]==p["text"] and e["source_end"]==len(units(p["clause"])))
                    require(any(prev["kind"]=="asr" and prev["text"].startswith(p["clause"])
                                and prev["end"]<asr["end"] for prev in events[:asr["id"]-1]))
                spans[d]=(e["source_end"],e["target_end"])
            if e["diagnostic"]:require(p["final"] and not spans[d][1])
            if e["eligible"] or e["diagnostic"]:admitted.add(i)
        if k in ("pcm","playable","consumed"):
            n=e["decision"]
            require(n in admitted and e["eligible"]==events[n-1]["eligible"])
            require(e["voice"]==inventory()[d] and n==p.get("decision",p["id"]))
            require((n,k) not in origins)
            origins[n,k]=i
        if k=="playable":
            require(e["buffer"]>=RATE*.08 and e["loud"]>=RATE*.01)
        if k=="consumed":
            require(e["verified"] and e["offset"]==offsets[d] and e["samples"]>=p["buffer"])
            require(e["packets"]>0 and len(e["digest"])==64)
            require(abs(e["virtual_end"]-p["virtual_start"]-1000*e["samples"]/RATE)<.01)
            offsets[d]+=e["samples"]
            terminals.add(n)
        if k=="failure" and e["error"]=="render_failed":terminals.add(e["parent"])
    require(admitted==terminals)


def summary(rows,legacy=False):
    counts=Counter()
    times=defaultdict(list)
    reasons=Counter()
    failures=Counter()
    for row in rows:
        if legacy:check(row)
        else:trace(row)
        end=row["frames"]/16
        events=row["events"]
        onset=row["onset"]
        first={}
        approved=set(e.get("decision") for e in events if e["kind"]=="consumed")
        early=False
        conflict=False
        for e in events:
            if len(e.get("attempts",[]))==2:
                times["retry_cost"].append(e["attempts"][1])
                counts["retries"]+=1
            k=e["kind"]
            if k=="failure":failures[e["error"]]+=1
            if k=="asr":
                if e["stable"]:first.setdefault("stable",e["ms"])
                if not e["final"] and e["text"]:first.setdefault("partial",e["ms"])
            if k=="mt" and not e["final"]:first.setdefault("tentative",e["ms"])
            if k=="decision":
                conflict|=e["conflict"]
                reasons[e["reason"]]+=1
                times["debt"].append(e["debt"])
                if e["eligible"]:first.setdefault("commit",e["ms"])
            if k=="mt" and "age" in e:times["mt_queue"].append(e["age"])
            if k in ("input_end","pcm","playable","consumed"):
                if k=="input_end" or legacy or e.get("decision") in approved:
                    first.setdefault(k,e["ms"])
            if k=="playable" and e.get("eligible") and e["decision"] in approved:
                first.setdefault("candidate_buffer",e["ms"])
                early|=e["ms"]<end and e["released"]<row["frames"]
            if k=="consumed":first.setdefault("virtual_drain",e["virtual_end"])
        if "playable" in first:times["relative_to_end"].append(first["playable"]-end)
        for k,v in first.items():
            times[k].append(v)
            if onset is not None:times["onset_"+k].append(v-onset)
        if not legacy:
            times["drift"].append(row["queue"]["drift"])
            times["backlog"].append(row["queue"]["backlog"])
            counts["coalesced"]+=row["queue"]["coalesced"]
        counts.update(early=early,conflicts=conflict,early_without_conflict=early and not conflict,
                    missing_buffer="playable" not in first,failures=any(e["kind"]=="failure" for e in events),
                    candidate_deferred="candidate_buffer" not in first,
                    under_three=first.get("candidate_buffer",math.inf)<3000,
                    early_any=first.get("playable",math.inf)<end,
                    captions=any(e["kind"]=="mt" and e["final"] for e in events))
    return dict(n=len(rows),**counts,reasons=reasons,failure_causes=failures,times={k:stats(v) for k,v in times.items()})


def duplex(meta,records):
    legacy=meta["kind"]=="legacy"
    groups=defaultdict(list)
    usable=defaultdict(list)
    seen=set()
    interrupted=0
    faults=Counter()
    ids=set()
    for entry in records:
        row=entry["row"]
        src,dst=entry["src"],entry["dst"]
        key=src+"-"+dst
        require((key,entry["index"]) not in seen)
        seen.add((key,entry["index"]))
        if entry["state"]=="error":
            require(not row or "failure" in row)
            faults[(row or {}).get("message","worker_error")]+=1
            continue
        if legacy and row["queue"]["drops"]:
            faults["incomplete_audio"]+=1
            faults["dropped_frames"]+=row["queue"]["drops"]
            continue
        require(row["src"]==src and row["targets"]==[dst] and entry["state"]=="complete")
        if meta["kind"]!="authored":
            ordered=sorted((r for r in refs("asr").values() if r["language"]==src),
                           key=lambda r:r["audio"]["frames"])
            clip=ordered[entry["index"]]
            require(row["frames"]==clip["audio"]["frames"])
            if not legacy:require(row["key"]==clip["id"])
        receipt=entry["receipt"]
        if not legacy:
            require(receipt["profile"]==row["profile"]==meta["settings"]["profile"])
            require(receipt["generation"]==row["generation"] and not receipt["delivery"])
            require(row["uid"] not in ids)
            ids.add(row["uid"])
            received=[e for e in row["events"] if e["kind"]=="consumed"]
            require((receipt["samples"] or 0)==sum(e["samples"] for e in received))
            require(bool(receipt["verified"])==bool(received))
            require(bool(receipt["early"])==bool(summary([row])["early"]))
            require(receipt["scheduled"]==row["frames"]/16)
        groups[key].append(row)
        if entry["gap"]>2000:interrupted+=1
        else:usable[key].append(row)
    failed_by_route=Counter(r["src"]+"-"+r["dst"] for r in records if r["state"]!="complete" or
                             r["row"].get("queue",{}).get("drops"))
    reciprocal=0
    for left,right in zip(records[::2],records[1::2],strict=True):
        reciprocal+=all(z["receipt"].get("early") and z["gap"]<=2000 for z in (left,right))
        a,b=left["row"],right["row"]
        require(left["src"]==right["dst"] and left["dst"]==right["src"])
        if not a or not b:continue
        require(abs(a["origin"]-b["origin"])<min(a["frames"],b["frames"])/16)
    sizes=dict(all=3,short=1,long=1,full=10)
    require(len(records)==(6 if meta["kind"]=="authored" else 6*sizes[meta["settings"]["scope"]]))
    result=summary([r for v in groups.values() for r in v],legacy)
    clean=summary([r for v in usable.values() for r in v],legacy)
    return dict(attempted=len(records),reciprocal=reciprocal,failed_by_route=failed_by_route,faults=faults,errors=len(records)-result["n"],all_active=result,interrupted=interrupted,uninterrupted=clean,
                routes={k:summary(v,legacy) for k,v in groups.items()})


def sustained(meta,records):
    rows=sorted(records[:-1],key=lambda r:r["index"])
    end=records[-1]
    expected=meta["settings"]["minutes"]*60000
    due=0
    gaps=[]
    stages=[]
    failed=Counter()
    slips=[]
    for i,r in enumerate(rows):
        ref=refs("asr")[r["key"]]
        require(r["index"]==i and r["due"]==due and r["start"]>=due and due<expected)
        require(ref["language"]==r["src"])
        due+=ref["audio"]["frames"]/16
        slips.append(r["start"]-r["due"])
        gaps.append(abs(r["wall"]-r["elapsed"]))
        if "failure" in r:
            failed[r["failure"]]+=1
        else:
            row=r["row"]
            require(row["generation"]==i and row["src"]==r["src"] and row["targets"]==[r["dst"]])
            require(row["frames"]==ref["audio"]["frames"])
            stages.append(row)
    gap=max(gaps+[abs(end["wall"]-end["elapsed"])])
    require(end["interrupted"] or (gap<=2000 and due>=expected and end["elapsed"]>=expected))
    routes=defaultdict(list)
    for row in stages:routes[row["src"]+"-"+row["targets"][0]].append(row)
    by_route=Counter(r["src"]+"-"+r["dst"] for r in rows)
    return dict(minutes=expected/60000,n=len(rows),processed=summary(stages),rejected=failed,
                attempts=by_route,routes={k:summary(v) for k,v in routes.items()},
                complete=not end["interrupted"],elapsed=end["elapsed"],wall=end["wall"],max_gap=gap,
                slip=stats(slips),peak_rss=max(r["rss"] for r in records),cpu=end["cpu"])
