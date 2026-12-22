"""Additional original continuing probes, reported as a separate unscored set."""
from datetime import datetime, timezone
from pathlib import Path

from .acquire import atomic, encode, sha
from .live import units
from .mt import Policy, Translator

PROMPTS = [
    ("en","The weather is very pleasant today.", "we can see the mountains.", "the water is calm."),
    ("en","There are many trees near the river.", "there is a small house.", "the garden is beautiful."),
    ("en","Welcome to our school.", "we are happy to see you.", "we hope you enjoy your visit."),
    ("vi","Hôm nay trời rất đẹp.", "chúng ta có thể đi bộ.", "trời rất mát."),
    ("ur","آج موسم بہت اچھا ہے۔", "ہوا چل رہی ہے۔", "آسمان صاف ہے۔"),
]


def main():
    backend = Translator()
    trials = []
    try:
        for i,(src,*sentences) in enumerate(PROMPTS):
            for dst in ("en","vi","ur"):
                if src==dst:
                    continue
                p = Policy(f"extra-{i}-{dst}",src,dst,"agreement")
                events = []
                text = ""
                for k,s in enumerate(sentences):
                    text = (text+" "+s).strip()
                    target = backend(text,src,dst)
                    events.extend(p.push(text,target,2000*(k+1),len(units(text)),k==2))
                trials.append(dict(source=src,target=dst,events=events,
                                   early=any(e["kind"]=="commit" and e["source_end"]<6000 for e in events),
                                   conflict=p.conflicted))
    finally:
        backend.close()
    data = encode(trials)
    now = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    atomic(Path("private/phase-4")/f"extra-{now}.json",data)
    result = dict(sha256=sha(data), run=now, attempts=len(trials),
                  early=sum(r["early"] for r in trials), conflicts=sum(r["conflict"] for r in trials))
    atomic(Path("reports/phase-4/continuation.json"),encode(result))
    print(result)


if __name__=="__main__":
    main()
