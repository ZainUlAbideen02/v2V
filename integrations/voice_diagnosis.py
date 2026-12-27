"""Aggregate-only local diagnostic. Development split, no devices or saved audio."""
import argparse
from collections import Counter
from contextlib import closing
from time import perf_counter

import numpy as np

from integrations.meaning_study import pcm, summary
from v2v.conversation import generation_loop
from v2v.live import dev, errors, signal
from v2v.meaning import listen
from v2v.microphone import interpret
from v2v.mt import chrf
from v2v.native import Native
from v2v.profiles import Profiles, translate


def evaluate(stack, source, target):
    if source == target or not stack.reg.leg(source, target):
        raise ValueError("Choose two distinct languages with direct translation")
    refs = {r["source_id"]: r["translation"] for r in dev("speech_translation")
            if r["language"] == source and r["target_language"] == target}
    if not refs:
        raise ValueError("No paired development references for this direction")
    counts, voice = Counter(), Counter()
    measured, diagnostic, times = [], [], []
    for row in dev("asr"):
        if row["language"] != source or row["source_id"] not in refs:
            continue
        x = signal(row)
        if not 3200 <= len(x) <= 240000 or np.max(np.abs(x)) < .003:
            counts["excluded"] += 1
            continue
        raw = pcm(x)
        start = perf_counter()
        output = interpret(stack, raw, source, target, True)
        times.append(perf_counter() - start)
        counts.update(errors(row["transcript"], output.get("source", "")))
        ref = refs[row["source_id"]]
        text = output.get("target", "")
        measured.append((text, ref))
        counts["missing_translation"] += int(not text)
        counts["missing_audio"] += int(not output.get("pcm"))
        if text:
            heard, _ = listen(stack, output, target)
            voice.update(errors(text, heard))
            voice["empty_or_unavailable"] += int(not heard)
        # Independent translation diagnostic only. Never supply reference text to ASR.
        control = translate(stack.mt, row["transcript"], source, target, retry=True)["text"]
        if control and generation_loop(control):
            control = ""
        diagnostic.append((control, ref))
        counts["missing_control"] += int(not control)
    if not measured:
        raise ValueError("No eligible recordings")
    print(source, target, "n", len(measured), "ASR", dict(counts),
          "chrF2 from speech / reference", chrf(measured), chrf(diagnostic),
          "voice round trip against written target", dict(voice),
          "forward p50/p95 ms", summary(times), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("first")
    parser.add_argument("second")
    parser.add_argument("--mac-voice")
    parser.add_argument("--neural-voice")
    args = parser.parse_args()
    with closing(Profiles("small")) as models:
        if args.neural_voice:
            from v2v.neural import Voices
            models.native = Voices(args.neural_voice, args.mac_voice)
        elif args.mac_voice:
            models.native = Native(args.mac_voice)
        try:
            evaluate(models, args.first, args.second)
            evaluate(models, args.second, args.first)
        finally:
            if args.mac_voice or args.neural_voice:
                models.native.close()
