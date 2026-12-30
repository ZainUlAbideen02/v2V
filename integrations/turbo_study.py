"""Serial paired forward ASR with identical generated and development inputs."""
import argparse
from unittest.mock import patch
from collections import defaultdict, Counter
from contextlib import closing
from copy import copy
from time import perf_counter

import numpy as np
import psutil

from integrations.capture_study import FRESH
from integrations.meaning_study import ROUTES, pcm, synth
from integrations.recognition_study import score
from v2v.conversation import generation_loop
from v2v.live import dev, signal
from v2v.microphone import interpret
from v2v.mt import chrf
from v2v.profiles import Profiles, translate
from v2v.turbo import Turbo


def trials(stack):
    targets = defaultdict(list)
    for row in dev("speech_translation"):
        targets[row["source_id"]].append((row["target_language"], row["translation"]))
    for row in dev("asr"):
        x = signal(row)
        if 3200 <= len(x) <= 240000 and np.max(np.abs(x)) >= .003:
            yield "dev", row["language"], row["transcript"], x, targets[row["source_id"]]
    for src,dst,text in [ROUTES[1], ROUTES[6], ROUTES[2], ROUTES[3], FRESH[4], FRESH[5],
                         FRESH[7], ("en","ur","The date is May fifth, not May sixth."),
                         ("ur","en","علی، meeting کل ہے۔")]:
        x = synth(stack,src,text)
        for kind, level in [("normal",1.), ("quiet",.006/max(abs(x)))]:
            yield kind, src, text, x*level, [(dst,None)]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--quality", action="store_true", help="Compare translation and cue changes")
    args = parser.parse_args()
    with closing(Profiles("small")) as stack:
        start = perf_counter()
        with closing(Turbo()) as turbo:
            print("load ms", round((perf_counter()-start)*1000), flush=True)
            candidate = copy(stack)
            candidate.turbo = turbo
            candidate.turbo_for = set(stack.reg.codes["asr"])
            print("eligible", len([k for k,v in stack.reg.codes["asr"].items() if v in turbo.codes]))
            if args.quality:
                from integrations.quality_mt import Comparisons
                comparison = Comparisons(stack.mt)
            rss = Counter()
            counts, times, pairs = defaultdict(Counter), defaultdict(list), defaultdict(list)
            for i,(group,src,script,x,directions) in enumerate(trials(stack)):
                raw = pcm(x)
                for j in (i%2, 1-i%2):
                    view = (stack,candidate)[j]
                    key = group, src, j
                    mt_ms = []
                    def timed(*args, **kwargs):
                        result = translate(*args, **kwargs)
                        mt_ms.append(result["elapsed"])
                        return result
                    start = perf_counter()
                    try:
                        with patch("v2v.microphone.translate", timed):
                            item = interpret(view, raw, src, directions[0][0], False)
                    except (RuntimeError, ValueError):
                        item = {}
                    times[key].append(1000*(perf_counter()-start))
                    rss[key] = max(rss[key], psutil.Process().memory_info().rss)
                    text = item.get("source","")
                    counts[key].update(score(script,text,src))
                    counts[key]["mt_blank"] += int(not item.get("target"))
                    for k,(dst,ref) in enumerate(directions):
                        if ref is None:
                            continue
                        target = item.get("target","")
                        if k and text:
                            mt_ms.clear()
                            target = timed(stack.mt,text,src,dst,retry=True)["text"]
                        if args.quality:
                            comparison.add(group, ("small","turbo")[j], src, dst, ref, target,
                                           sum(mt_ms))
                        pairs[src,dst,j].append(("" if generation_loop(target) else target,ref))
                if args.quality and group == "dev":
                    for dst,ref in directions:
                        comparison.compare(group, src, dst, script, ref, i)
                if (i+1)%5 == 0:
                    print("cases",i+1,flush=True)
            for key,total in sorted(counts.items()):
                print(key, dict(total), np.round(np.percentile(times[key],[50,95])), round(rss[key]/2**20))
            for key,data in sorted(pairs.items()):
                print("chrF2",key,chrf(data))
            if args.quality:
                comparison.reserved()
                comparison.report()
            print("RSS MiB",round(psutil.Process().memory_info().rss/2**20))


if __name__ == "__main__":
    main()
