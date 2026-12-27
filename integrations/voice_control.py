"""Read the same development text with installed voices. Never save audio or text."""
import argparse
from collections import Counter
from contextlib import closing
from threading import Event

import numpy as np

from v2v.complete import decode
from v2v.live import dev, errors, signal
from v2v.meaning import resample
from v2v.native import Native
from v2v.profiles import Profiles


def compare(stack, lang, native):
    code = stack.reg.codes["asr"][lang]
    engines = ["recorded", "espeak"]
    if lang in native.labels:
        engines.append("macOS")
    scores = {key: Counter() for key in engines}
    for row in dev("asr"):
        if row["language"] != lang:
            continue
        recorded = signal(row)
        if not 3200 <= len(recorded) <= 240000 or np.max(np.abs(recorded)) < .003:
            continue
        text = row["transcript"]
        for key, score in scores.items():
            audio = recorded
            if key != "recorded":
                if key == "macOS":
                    raw = native.render(lang, text)
                else:
                    raw = b"".join(p for p, _, _ in stack.voice.chunks(lang, text, Event()))
                audio = resample(raw, 22050)
            # Same gain, ASR and scoring for the original and both re-renderings.
            x = audio * min(8., .9 / float(np.max(np.abs(audio))))
            heard, _ = decode(stack.models[stack.default], x, code)
            score.update(errors(text, heard))
            score.update(n=1, empty=int(not heard))
    for key, score in scores.items():
        print(lang, key, dict(score), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("languages", nargs="+")
    parser.add_argument("--mac-voice", required=True)
    args = parser.parse_args()
    with closing(Profiles("small")) as stack, closing(Native(args.mac_voice)) as worker:
        for language in args.languages:
            compare(stack, language, worker)
