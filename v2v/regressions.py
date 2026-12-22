"""Original, artificial v1 controller challenges. Never part of FLEURS scores."""
import json
from datetime import datetime, timezone
from pathlib import Path

from .acquire import atomic, encode, sha
from .live import units
from .mt import Policy, Translator

# A partial release is forbidden in every challenge. The final target is
# supplied by the script, never used as an inference prompt or model score.
CASES = [
    ("prohibition","en","vi","Please open","Please do not open the gate.",
     "Xin mở", "Xin đừng mở cổng."),
    ("correction","en","vi","Send 15","Send 15, sorry, 50 kilograms.",
     "Gửi 15", "Gửi 15, xin lỗi, 50 kilôgam."),
    ("repeat_name","en","vi","Call Mina","Call Mina, Mina, please.",
     "Gọi Mina", "Gọi Mina, Mina, làm ơn."),
    ("late_negation","ur","en","دروازہ کھولنا","دروازہ کھولنا نہیں ہے۔",
     "Open the door", "Do not open the door."),
    ("direction","vi","en","Rẽ trái","Rẽ trái, à không, rẽ phải.",
     "Turn left", "Turn left, no, turn right."),
    ("question","vi","en","Bạn có thể đi","Bạn có thể đi không?",
     "You can go", "Can you go?"),
    ("digits","ur","en","قیمت ۲۵","قیمت ۲۵ روپے ہے۔",
     "The price is 25", "The price is 25 rupees."),
    ("mixed","en","ur","Meet at لاہور","Meet at لاہور on Monday.",
     "لاہور میں", "پیر کو لاہور میں ملیں۔"),
    ("no_whitespace","ja","en","窓を開け","窓を開けないでください。",
     "Open the window", "Please do not open the window."),
    ("date","en","vi","On 20/12","On 20/12, not 21/12.",
     "Vào 20/12", "Vào 20/12, không phải 21/12."),
]


def check_cases(backend=None):
    private = []
    for name,src,dst,partial,final,first,last in CASES:
        if backend is not None:
            first = backend(partial,src,dst)
            last = backend(final,src,dst)
        for mode in ("wait","agreement"):
            policy = Policy(name,src,dst,mode)
            events = []
            for end in (1200,4400):
                events.extend(policy.push(partial,first,end,len(units(partial))))
            early = any(e["kind"]=="commit" for e in events)
            events += policy.push(final,last,5000,len(units(final)),True)
            spans = [e for e in events if e["kind"]=="commit"]
            private.append(dict(name=name,policy=mode,early=early,events=events,
                                finished=events[-1]["kind"]=="finish" and
                                "".join(e["text"] for e in spans)==last,
                                deferred=any("budget_defer" in e["reason"] for e in events)))
    return private


def useful(backend=None):
    """Explicit artificial continuing sequence with a low-risk clause boundary."""
    texts = ["The sky is blue.", "The sky is blue. birds sing.",
             "The sky is blue. birds sing. the sea is calm."]
    translations = ["Bầu trời xanh.", "Bầu trời xanh. chim hót.",
                    "Bầu trời xanh. chim hót. biển lặng."]
    policy = Policy("continuing","en","vi","agreement")
    events = []
    for i, (text, scripted) in enumerate(zip(texts,translations)):
        target = scripted if backend is None else backend(text,"en","vi")
        events += policy.push(text,target,(i+1)*1500,len(units(text)),i==2)
    return events


def metrics(rows, events):
    return dict(trials=len(rows), early_forbidden=sum(r["early"] for r in rows),
                completions=sum(r["finished"] for r in rows),
                budget_deferrals=sum(r["deferred"] for r in rows),
                continuing_early=sum(e["kind"]=="commit" for e in events if e["source_end"]<4500))


def main():
    script = check_cases()
    example = useful()
    model = Translator()
    try:
        real = check_cases(model)
        other = useful(model)
    finally:
        model.close()
    now = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    payload = encode(dict(version=1,script=script,model=real,script_example=example,model_example=other))
    atomic(Path("private/phase-4") / f"challenges-{now}.json",payload)
    summary = dict(run=now, schema=1, sha256=sha(payload), scripted=metrics(script,example),
                   real=metrics(real,other), human_semantic_review=None,
                   languages=sorted({v for row in CASES for v in row[1:3]}))
    atomic(Path("reports/phase-4/challenges.json"),encode(summary))
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
