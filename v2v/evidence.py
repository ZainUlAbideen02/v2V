"""Offline validation and aggregation. Never publish raw inputs, IDs or outputs."""
from collections import defaultdict
import json
import math
from pathlib import Path

from .acquire import atomic, encode, sha
from .measure import NUM, read
from .live import dev, errors
from .metrics import percentile


def require(condition):
    if not condition:
        raise ValueError("inconsistent evidence")


def validate(records):
    seen = set()
    for r in records:
        identity = (r["group"],r["key"])
        require(identity not in seen)
        seen.add(identity)
        last = end = 0
        spans = set()
        events = r["events"]
        require(events and events[-1]["kind"] in ("finish","cancel","failure"))
        for i,e in enumerate(events,1):
            require(i == len(events) or e["kind"] not in ("finish","cancel","failure"))
            require(e["version"]==1 and e["seq"]==i and e["ms"] >= last
                    and e["rate"] > 0 and e["source_end"] >= end
                    and e["utterance"]==events[0]["utterance"])
            if e["kind"] in ("commit","asr_final"):
                require(e["span"] not in spans)
                spans.add(e["span"])
            last, end = e["ms"], e["source_end"]
        for value in r["metrics"].values():
            require(value is None or (math.isfinite(value) and value >= 0))
        require(r["metrics"]["elapsed_ms"] + .01 >= last)
        if "rtf" in r["metrics"]:
            m = r["metrics"]
            require(m["duration_ms"] > 0 and math.isclose(m["compute_ms"]/m["duration_ms"],m["rtf"]))
    require(seen)


def aggregate(rows):
    result = {"n":len(rows)}
    for key in sorted(set().union(*(r["metrics"] for r in rows))):
        values = [r["metrics"][key] for r in rows if r["metrics"].get(key) is not None]
        if values:
            result[key] = dict(n=len(values), total=round(sum(values),6),
                               p50=round(percentile(values,.5),6), p95=round(percentile(values,.95),6))
    for out, a,b in [("wer","word_edits","words"), ("cer","char_edits","chars"),
                     ("weighted_rtf","compute_ms","duration_ms"), ("survival","surviving","partials"),
                     ("revision_rate","revisions","attempts"),("clipped_fraction","clipped","samples")]:
        if a in result and b in result and result[b]["total"]:
            result[out] = round(result[a]["total"]/result[b]["total"],6)
    return result


def summarize(data):
    meta, records = data["meta"], data["records"]
    stage = meta["stage"]
    require(stage in NUM and meta["version"]==1 and meta["unit"]=="ms")
    require(all(math.isfinite(meta[k]) and meta[k]>=0 for k in ("load_ms","warm_ms","rss_sample")))
    validate(records)
    if stage == "asr":
        from .recognition import CONFIG
        require(meta["config"] == CONFIG)
        inputs = {r["id"]:r for r in dev("asr")}
        coverage = set()
        for r in records:
            if r["key"] not in inputs:
                continue
            source = inputs[r["key"]]
            mode, language = r["group"].split("/")
            require(language==source["language"] and source["alignment"]==r["alignment"]
                    and source["source_id"]==r["source_id"])
            require(all(r["metrics"][k]==v for k,v in
                        errors(source["transcript"], r["output"]).items()))
            require(r["events"][-1]["source_end"]==source["audio"]["frames"])
            coverage.add((mode,r["key"]))
        if not meta["quick"]:
            require(coverage=={(m,k) for m in ("whole","stride2","stride4","auto") for k in inputs})
            require(len(records)==4*len(inputs)+5)
    if stage=="mt":
        from .check_mt import check
        check(data)
    if stage=="tts":
        from .check_tts import check
        check(data)
    groups = defaultdict(list)
    exercised = set()
    for r in records:
        group = r["group"]
        mode, code = group.split("/",1)
        if stage=="asr" and mode in ("whole","auto","stride2","stride4"):
            require("words" in r["metrics"])
            exercised.add(code)
            groups[mode+"/all"].append(r)
        elif stage=="mt" and mode in ("whole","wait","agreement","pivot","replay"):
            if mode=="whole" and r["output"]:
                exercised.add(code)
            groups[mode+"/all"].append(r)
        elif stage=="tts" and mode in ("small","grouped","replay"):
            if r["metrics"].get("samples"):
                exercised.add(code)
            groups[mode+"/all"].append(r)
        groups[group].append(r)
    result = {}
    for name, rows in sorted(groups.items()):
        result[name] = aggregate(rows)
        if stage=="mt" and all("reference" in r for r in rows):
            from .mt import chrf
            result[name]["chrf"] = chrf([(r["output"],r["reference"]) for r in rows])
    return dict(meta=meta, config_sha256=sha(encode(meta["config"])), records=len(records),
                percentile="linear (n-1)*q", exercised=sorted(exercised), groups=result,
                trace_sha256=sha(encode(data)))


def table(result):
    stage = result["meta"]["stage"]
    columns = {"asr":["wer","cer","weighted_rtf","first_partial_ms","first_stable_ms","empty"],
               "mt":["chrf","revision_rate","first_tentative_ms","first_commit_ms","conflicts"],
               "tts":["weighted_rtf","first_pcm_ms","first_playable_ms","underflow_ms","missing"]}[stage]
    lines = ["# Measured groups", "", "Run `"+result["meta"]["run"]+"` · "+str(result["records"])+
             " records. Times are p50 / p95 in ms. Counts are sums. A dash means unavailable.",
             "", "| Group | n | "+" | ".join(columns)+" |", "|---|---|"+"---|"*len(columns)]
    for key,g in result["groups"].items():
        cells = []
        for c in columns:
            v = g.get(c)
            if isinstance(v,dict):
                cells.append(f"{v['p50']:.2f} / {v['p95']:.2f}" if c.endswith("_ms") else str(v["total"]))
            else:
                cells.append("–" if v is None else f"{v:.4f}")
        lines.append(f"| {key} | {g['n']} | "+" | ".join(cells)+" |")
    return ("\n".join(lines)+"\n").encode()


def report(stage: str, run=None):
    root = Path(f"reports/phase-{NUM[stage]}")
    public = root/"summary.json"
    human = root/"RESULTS.md"
    verify = run is None
    if verify:
        run = json.loads(public.read_bytes())["meta"]["run"]
    data = read(stage, run)
    require(not data["meta"]["quick"])
    if stage=="mt":
        from .check_mt import verify_probes
        verify_probes(run)
    summary = summarize(data)
    if not verify:
        atomic(public, encode(summary))
        atomic(human, table(summary))
    require(public.read_bytes()==encode(summary) and human.read_bytes()==table(summary))
    print(json.dumps({"verified":stage,"records":summary["records"],"run":run}))
