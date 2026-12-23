"""Generate a sanitized, source-bound report once. Default operation is read only."""
import argparse,json,subprocess,re
from pathlib import Path
from .trials import ROOT,REPORT,MANIFEST,sha,encode
from .conversation_score import paired,duplex,sustained,require,refs,errors
from .assessment import policy
from .audit_runs import stats

DEST=REPORT/"results.json"
MODULES=["v2v/"+n+".py" for n in ("intent","assessment","conversation_score","conversation_report",
         "conversation","conversation_rooms","product","profiles","quiet","verify_conversation")]
MODULES+=["v2v/web/conversation.js","integrations/conversation.cjs"]


def digest(files):
    return {p:sha(Path(p).read_bytes()) for p in files}


def check_sources(meta):
    require(re.fullmatch("[0-9a-f]{40}",meta["git"]) and meta["sources"])
    for file,h in meta["sources"].items():
        require(re.fullmatch(r"v2v/[a-z_]+\.py",file))
        if sha(Path(file).read_bytes())!=h:
            historical=subprocess.check_output(["git","show",meta["git"]+":"+file])
            require(sha(historical)==h)


def result(file):
    require(re.fullmatch(r"[a-z]+-[0-9]+\.jsonl",file))
    data=(ROOT/file).read_bytes()
    meta,*rows=map(json.loads,data.splitlines())
    require(meta["manifest"]==MANIFEST and meta["version"]==1)
    kind=meta["kind"]
    require(file==f'{kind}-{meta["stamp"]}.jsonl')
    check_sources(meta)
    if kind=="paired":
        report=paired(rows)
    elif kind in ("gain","quiet"):
        report={}
        for r in rows:
            a=r["asr"]
            ref=refs("asr")[r["key"]]
            require(r["src"]==ref["language"])
            values=dict(recognized_words=len(a["text"].split()),active=bool(a["events"][:-1]),ms=a["elapsed"])
            if r["control"] not in ("silence","noise_only"):
                values.update(errors(ref["transcript"],a["text"]))
            report[r["src"]+"/"+r["control"]]=values
        require(len(report)==len(rows)==15)
    elif kind=="legacy" and meta["settings"]["scope"]=="all" and len(rows)<18:
        # Preserve explicit worker failures. A truncated stream without an
        # error record is not a valid experiment, even as a partial run.
        require(rows and rows[-1]["state"]=="error" and rows[-1]["row"] is None)
        report=dict(incomplete=True,logged=len(rows),expected=18,
                    failed=sum(r["state"]=="error" for r in rows))
    elif kind in ("duo","legacy","authored"):
        report=duplex(meta,rows)
    elif kind=="sustain":
        report=sustained(meta,rows)
    else:raise ValueError("unknown study")
    return dict(sha256=sha(data),meta=meta,report=report)


def matched(experiments,profile):
    def views(kind):
        runs=[name for name,d in experiments.items()
              if d["meta"]["kind"]==kind and d["meta"]["settings"]["profile"]==profile
              and d["meta"]["settings"]["scope"]=="all" and not d["report"].get("incomplete")
              and not d["report"]["interrupted"]]
        records=list(map(json.loads,(ROOT/max(runs)).read_bytes().splitlines()))[1:]
        return max(runs),{(r["src"],r["dst"],r["index"]):r for r in records}
    before,a=views("legacy")
    after,b=views("duo")
    require(a.keys()==b.keys())
    pairs=[]
    for key,x in a.items():
        y=b[key]
        if x["state"]!="complete" or y["state"]!="complete" or x["row"]["queue"]["drops"]:
            continue
        require(x["row"]["frames"]==y["row"]["frames"])
        if x["receipt"]["playable"] and y["receipt"]["playable"]:
            pairs.append((x["receipt"]["playable"],y["receipt"]["playable"]))
    return dict(before=before,after=after,attempted=len(a),paired=len(pairs),
                private_playable=[stats(s) for s in zip(*pairs)],
                visible_candidate_finals=sum(r["receipt"]["caption"] for r in b.values()))


def generate(files):
    require(len(files)==len(set(files)))
    experiments={file:result(file) for file in files}
    studies={(v["meta"]["kind"],v["meta"]["settings"].get("profile")) for v in experiments.values() if not v["report"].get("incomplete")}
    require(all((k,p) in studies for p in ("tiny","small") for k in ("duo","legacy")))
    require({"paired","quiet","authored","sustain"}<={k for k,p in studies})
    require(all(any(v["meta"]["kind"]=="sustain" and v["report"]["minutes"]==m
                    for v in experiments.values()) for m in (1,5)))
    scores=policy()
    require(scores["candidate_correction"]["emitted"]==0 and scores["challenge/candidate"]["forbidden"]==0)
    require(scores["benign/candidate"]["scripted_useful"]>0)
    return dict(version=1,delivery=False,reviewed=False,sources=digest(MODULES),
                policy=scores,matched={p:matched(experiments,p) for p in ("tiny","small")},experiments=experiments)


def verify_report():
    doc=json.loads(DEST.read_bytes())
    require(doc==generate(list(doc["experiments"])))
    print("Verified conversation evidence",len(doc["experiments"]),"journals. Delivery withheld.")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--write",nargs="+")
    args=parser.parse_args()
    if args.write:
        report=generate(args.write)
        REPORT.mkdir(exist_ok=True,parents=True)
        with DEST.open("xb") as out:
            out.write(encode(report))
    verify_report()
