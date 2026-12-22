"""Audit independent text, trace joins and exact commitment history offline."""
import json
from pathlib import Path

from .acquire import sha
from .live import dev
from .measure import read
from .translation import CONFIG, replay, schedule
from .evidence import require
from .regressions import metrics


def check(data):
    cfg = data["meta"]["config"]
    require(cfg==dict(CONFIG,asr_run=cfg["asr_run"]))
    from .acquire import encode
    prior = json.loads(Path("reports/phase-3/summary.json").read_bytes())
    asr = read("asr",cfg["asr_run"])
    require(sha(encode(asr)) == prior["trace_sha256"])
    by_clip = {r["key"]:r for r in asr["records"] if r["group"].startswith("stride4/")}
    ids = {i["id"]:i for key in ("mt","speech_translation") for i in dev(key)}
    observed = set()
    for r in data["records"]:
        mode, pair = r["group"].split("/")
        elapsed = 0
        for i,a in enumerate(r["arrivals"]):
            require(a["compute_ms"]>=0)
            elapsed = max(elapsed,a["ms"])+a["compute_ms"]
            for e in r["events"][i*2:i*2+2]:
                require(e["scheduled_ms"]==elapsed and e["source_end"]==a["ms"]
                        and e["stream"]==r["key"] and e["rate"]==1000)
        require(abs(r["metrics"]["compute_ms"]-sum(a["compute_ms"] for a in r["arrivals"]))<1e-6)
        require(len(r["events"])==2*len(r["arrivals"])+1)
        if mode=="paced":
            require(r["metrics"]["elapsed_ms"]>=9000)
            continue
        gold = ids[r["key"]]
        require(r["pivot"] in ({i["language"] for i in ids.values()} -
                {gold["language"],gold["target_language"]}) if mode=="pivot" else r["pivot"] is None)
        require(pair==gold["language"]+"-"+gold["target_language"])
        require(r["reference"]==gold["translation"])
        if mode=="replay":
            source = by_clip[r["asr_key"]]
            require(source["source_id"]==gold["source_id"] and
                    source["alignment"]==gold["alignment"]==r["alignment"])
            scheduled = list(replay(source))
        else:
            scheduled = list(schedule(gold["transcript"]))
            if mode in ("whole","pivot"):
                scheduled = scheduled[-1:]
        require([a["text"] for a in r["arrivals"]]==[x[0] for x in scheduled])
        require([a["ms"] for a in r["arrivals"]]==[x[1] for x in scheduled])
        require(all(a["compute_ms"]>=0 for a in r["arrivals"]))
        committed = [e for e in r["events"] if e["kind"]=="commit"]
        require(len(committed)==r["metrics"]["commits"])
        if not r["metrics"]["conflicts"]:
            require("".join(e["text"] for e in committed)==r["output"] or
                    not r["output"].strip())
        observed.add((mode,r["key"]))
    if not data["meta"]["quick"]:
        require(observed=={(m,key) for key,row in ids.items() for m in
                           (["replay"] if row["task"]=="speech_translation" else
                            ["whole","pivot","agreement","wait"])})
        require(len(data["records"])==307)


def verify_probes(run):
    for name,prefix in [("challenges","challenges"),("continuation","extra"),("boundary","boundary")]:
        summary = json.loads(Path(f"reports/phase-4/{name}.json").read_bytes())
        key = summary.get("run",summary["sha256"])
        raw = Path(f"private/phase-4/{prefix}-{key}.json").read_bytes()
        require(sha(raw)==summary["sha256"])
        probes = json.loads(raw)
        if name=="challenges":
            require(summary["scripted"]==metrics(probes["script"],probes["script_example"]))
            require(summary["real"]==metrics(probes["model"],probes["model_example"]))
        else:
            require(len(probes)==summary["attempts"] and sum(t["early"] for t in probes)==summary["early"]
                    and sum(t["conflict"] for t in probes)==summary["conflicts"])
    from .probe_mt import summary as probe_summary
    probe = json.loads(Path("reports/phase-4/probe.json").read_bytes())
    payload = json.loads(Path(f"private/phase-4/probe-{probe['sha256']}.json").read_bytes())
    require(probe_summary(payload)==probe and probe["run"]==run)
