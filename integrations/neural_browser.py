"""End of synthetic speech to a real Chrome AudioBuffer, no playback."""
import base64
from contextlib import closing
from copy import copy
from pathlib import Path
import numpy as np

from integrations.capture_study import browser, speech, at_rate, FRESH
from integrations.meaning_study import ROUTES
from integrations.neural_study import SPEC
from v2v.neural import Voices
from v2v.profiles import Profiles


def main():
    cases = [ROUTES[1], ROUTES[6], ROUTES[2], ROUTES[3], ROUTES[5],
             ("en", "hi", ROUTES[0][2]), FRESH[6], ("en", "ur", FRESH[1][2])]
    with closing(Profiles("small")) as stack, closing(Voices(SPEC)) as voices:
        candidate = copy(stack)
        candidate.native = voices
        scripts = [Path("v2v/web/mic.js").read_text()]
        with browser(stack, scripts=scripts) as baseline, browser(candidate, scripts=scripts) as preview:
            fixtures = [(a,b,at_rate(speech(stack.voice,a,t),48000)) for a,b,t in cases]
            for a,b,x in fixtures[:6]:
                voices.render(b, _warm_text(b))
            for peak in (None, .006):
                times = [[], []]
                for i, (src, dst, x) in enumerate(fixtures):
                    if peak:
                        x = x*(peak/max(abs(x)))
                    end = 51 + np.flatnonzero(abs(x) > max(abs(x))*.003)[-1]//960
                    raw = base64.b64encode(np.pad(x.astype("<f4"), 48000).tobytes()).decode()
                    targets, held = [], []
                    for j in (i%2, 1-i%2):
                        run = preview if j else baseline
                        label = voices.labels[dst] if j else "eSpeak NG"
                        rows, = run(raw=raw, rate=48000, srcTag=src, dstTag=dst, real=True, label=label)
                        assert len(rows) == 1
                        row = rows[0]
                        targets.append(row["target"])
                        held.append(row.get("withheld"))
                        if held[-1]:
                            assert held[-1] == "date" and (src,dst) in (("en","ur"),("ur","en"))
                            continue
                        times[j].append(round(row["ready"] + 20*(row["end"]-end)))
                    assert targets[0] == targets[1] and held[0] == held[1]
                    if held[0]:
                        print("Excluded text-only pair", src, dst, peak, held[0])
                print(peak, times, np.percentile(times,[50,95],axis=1), flush=True)


def _warm_text(lang):
    from integrations.neural_study import LANGS, ROOT
    return (ROOT/"panel.txt").read_text().splitlines()[0].split("|")[LANGS.index(lang)]


if __name__ == "__main__":
    main()
