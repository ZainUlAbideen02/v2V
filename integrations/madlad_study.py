"""Direct text diagnostics. No microphone, audio, official test rows or raw text logs."""
import argparse
from collections import defaultdict
from contextlib import closing
import json
from pathlib import Path
from time import perf_counter

import numpy as np
import psutil

from v2v.conversation import generation_loop
from v2v.fidelity import conflict
from v2v.live import dev
from v2v.madlad import Madlad
from v2v.meaning import changes
from v2v.mt import chrf
from v2v.profiles import Profiles, translate

ROUTES = ("en:ur", "ur:en", "es:fr", "fr:de", "de:es", "en:vi", "vi:en", "ur:vi", "vi:ur")


def panel(dialogue=False):
    if dialogue:
        rows = json.loads(Path("private/madlad/dialogue.json").read_text())
        for pair in ROUTES:
            src, dst = pair.split(":")
            for row in rows:
                yield "dialogue", src, dst, row[src], row[dst]
        return
    rows = json.loads(Path("private/sprint/reserved.json").read_text())
    for pair in ROUTES:
        src, dst = pair.split(":")
        for row in rows:
            yield "short", src, dst, row[src], row[dst]
    for row in dev("speech_translation"):
        yield "dev", row["language"], row["target_language"], row["transcript"], row["translation"]


def measure(stack, model, dialogue):
    groups = defaultdict(list)
    for group, src, dst, text, ref in panel(dialogue):
        groups[group, src, dst].append((text, ref))
    for (group, src, dst), examples in groups.items():
        scores, times = [], []
        flagged = held = 0
        for text, ref in examples:
            start = perf_counter()
            if model:
                try:
                    target = model(text, src, dst)
                except ValueError:
                    target = ""
            else:
                target = translate(stack.mt, text, src, dst, retry=True)["text"]
                if generation_loop(target):
                    target = ""
            times.append(1000 * (perf_counter() - start))
            scores.append((target, ref))
            flagged += bool(changes(ref, target, dst))
            held += bool(target and conflict(text, target, src, dst))
        p50, p95 = np.percentile(times, [50, 95])
        print(group, src, dst, len(scores), round(chrf(scores), 2),
              sum(not t for t, _ in scores), flagged, held, round(p50), round(p95), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("engine", choices=["m2m100", "madlad"])
    parser.add_argument("--dialogue", action="store_true")
    args = parser.parse_args()
    with closing(Profiles()) as stack:
        if args.engine == "madlad":
            start = perf_counter()
            with closing(Madlad(stack.reg, ",".join(ROUTES))) as model:
                print("Verify and load ms", round(1000 * (perf_counter() - start)), flush=True)
                measure(stack, model, args.dialogue)
        else:
            measure(stack, None, args.dialogue)
        print("Final process RSS MiB", round(psutil.Process().memory_info().rss / 2**20))


if __name__ == "__main__":
    main()
