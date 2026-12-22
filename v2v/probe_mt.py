"""Additional original continuing inputs and diagnostic replay of failed dev calls."""
import json
from collections import Counter
from pathlib import Path

from .acquire import atomic, encode, sha
from .measure import read
from .live import inside, units
from .mt import Translator, Policy

PROMPTS = [
    ("en", "the sun is shining.", "the wind is blowing.", "the sea is calm."),
    ("en", "hello everyone!", "welcome back!", "let us begin."),
    ("vi", "chào các bạn!", "rất vui được gặp các bạn!", "chúng ta bắt đầu."),
    ("ur", "صبح بخیر۔", "آج موسم اچھا ہے۔", "آسمان صاف ہے۔"),
]


def probes(model):
    for i, (src, *phrases) in enumerate(PROMPTS):
        for dst in ("en","ur","vi"):
            if src == dst:
                continue
            p = Policy(f"probe-{i}-{dst}", src, dst, "agreement")
            events = []
            for n in range(1,4):
                text = " ".join(phrases[:n])
                try:
                    target = model(text,src,dst)
                except (ValueError, RuntimeError):
                    target = ""
                events.extend(p.push(text, target, n*1500, len(units(text)), n==3))
            yield dict(src=src, dst=dst, events=events, conflict=p.conflicted)


def diagnose(model, data):
    failures = Counter()
    for row in data["records"]:
        if not row["metrics"]["failures"]:
            continue
        last = ""
        for arrival, event in zip(row["arrivals"],row["events"][::2]):
            text = arrival["text"]
            if text.strip() and text != last and not event["text"]:
                try:
                    model(text,*row["group"].split("/")[1].split("-"))
                    failures["now_passed"] += 1
                except (ValueError,RuntimeError) as exc:
                    label = str(exc)
                    failures[label if label in {"invalid or capped generation",
                             "input budget or tag violation","invalid result"} else "other"] += 1
            last = text
    return failures


def summary(payload):
    rows = payload["trials"]
    return dict(failed_updates=sum(not e["text"] for t in rows for e in t["events"]
                                   if e["kind"] in ("tentative","revise")),
                completions=sum(bool(t["events"][-2]["text"]) for t in rows),
                attempts=len(rows), conflicts=sum(t["conflict"] for t in rows),
                early=sum(any(e["kind"]=="commit" and e["source_end"]<4500
                              for e in t["events"]) for t in rows),
                diagnostics=payload["diagnostics"], run=payload["run"], sha256=sha(encode(payload)))


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", help="full private MT run for a fresh review checkout")
    args = parser.parse_args()
    root = Path("reports/phase-4")
    run = args.run or json.loads((root/"summary.json").read_bytes())["meta"]["run"]
    data = read("mt",run)
    if data["meta"]["quick"]:
        raise ValueError("full run required")
    from .evidence import summarize
    summarize(data)
    model = Translator()
    try:
        payload = dict(run=run,trials=list(probes(model)),diagnostics=diagnose(model,data))
    finally:
        model.close()
    result = summary(payload)
    atomic(inside(Path("private"),f"phase-4/probe-{result['sha256']}.json"),encode(payload))
    atomic(root/"probe.json",encode(result))
    print(json.dumps(result))
