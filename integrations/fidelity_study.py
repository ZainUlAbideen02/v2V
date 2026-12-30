"""Local diagnostic panels, aggregate counts only. Reuses development data."""
from collections import Counter
from contextlib import closing
import json
from pathlib import Path

import numpy as np

from integrations.capture_study import FRESH, HOLDOUT
from integrations.meaning_study import ROUTES, synth
from v2v.conversation import generation_loop
from v2v.fidelity import check_instruction, conflict
from v2v.live import dev, errors, signal
from v2v.profiles import Profiles, translate
from v2v.turbo import Turbo


def text_panel(stack):
    cases = list(ROUTES) + list(HOLDOUT)
    rows = json.loads(Path("private/sprint/reserved.json").read_text())
    for row in rows:
        for a, b in (("en","ur"), ("ur","en"), ("vi","ur"), ("ur","vi"), ("en","vi"),
                     ("vi","en"), ("es","fr"), ("fr","de"), ("de","es")):
            cases.append((a, b, row[a]))
    counts = Counter()
    for src, dst, text in cases:
        raw = translate(stack.mt, text, src, dst, retry=True)["text"]
        if not raw or generation_loop(raw):
            counts["baseline failure"] += 1
            continue
        reason = conflict(text, raw, src, dst)
        candidate = raw
        if not reason:
            candidate, reason = check_instruction(stack, text, raw, src, dst, lambda: False)
        counts[reason or ("changed" if raw != candidate else "unchanged")] += 1
    print("Reused text", len(cases), dict(counts), flush=True)


def recognition_panel(stack, model):
    groups = {"generated": Counter(), "dev": Counter()}

    def measure(group, src, audio, ref):
        if not 3200 <= len(audio) <= 240000 or np.max(np.abs(audio)) < .003:
            return
        x = np.array(audio, dtype="f", copy=True)
        x *= min(8., .9 / np.max(np.abs(x)))
        result = model._result(x, src, return_scores=True)
        raw = model.decode(result.sequences_ids[0])
        counts = groups[group]
        counts.update(n=1, **errors(ref, raw))
        if not model.accept(result):
            counts.update(held=1, held_errors=errors(ref, raw)["word_edits"],
                          held_words=len(ref.split()))

    for src, _, text in ROUTES + FRESH + HOLDOUT:
        measure("generated", src, synth(stack, src, text), text)
    for row in dev("asr"):
        measure("dev", row["language"], signal(row), row["transcript"])
    for group, counts in groups.items():
        print(group, dict(counts))


if __name__ == "__main__":
    with closing(Profiles()) as stack:
        text_panel(stack)
        with closing(Turbo()) as turbo:
            recognition_panel(stack, turbo)
