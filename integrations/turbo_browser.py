"""Exercise the product CLI, real model dispatch and served JS with muted generated audio."""
import base64
from pathlib import Path
import sys
from time import perf_counter
from unittest.mock import patch

import numpy as np

from integrations.capture_study import FRESH, at_rate, browser, speech
from integrations.meaning_study import ROUTES
from integrations.mic_browser import stream
from integrations.neural_study import SPEC
from v2v import meaning, microphone, product

ARGS = ["--port", "0", "--turbo-for", "ur,en,vi,es", "--neural-voice", SPEC,
        "--mac-voice", "ar=ar-001,vi=vi-VN"]


def exercise(stack, http):
    forward, reverse, stages = [], [], {}

    def observe(fn, name, log=None):
        def call(*args, **kwargs):
            if log is not None:
                model, _, code = args
                assert model is stack.turbo or model is stack.models["small"]
                log.append((code, model is stack.turbo))
            start = perf_counter()
            result = fn(*args, **kwargs)
            stages[name] = round(stages.get(name, 0)+(perf_counter()-start)*1000, 2)
            if name == "mt" and (result["error"] or result["repeated"]):
                print("MT diagnostics", result["error"], result["repeated"], len(result["attempts"]), flush=True)
            if name == "server" and args[4] and "pcm" not in result:
                print("No voice", args[2:4], result.get("error"), result.get("warning"), flush=True)
            if name == "server" and len(forward) == 1:
                print("First phrase", stages, flush=True)
            return result
        return call

    rejected = []
    accept = stack.turbo.accept

    def record_score(result):
        allowed = accept(result)
        if not allowed:
            rejected.append(result.scores[0])
        return allowed

    selected = stack.turbo_for
    with (patch.object(stack.turbo, "accept", record_score),
          patch.object(microphone, "decode", observe(microphone.decode, "asr", forward)),
          patch.object(meaning, "decode", observe(meaning.decode, "reverse", reverse)),
          patch.object(microphone, "translate", observe(microphone.translate, "mt")),
          patch.object(stack.native, "render", observe(stack.native.render, "voice")),
          patch.object(microphone, "interpret", observe(microphone.interpret, "server")),
          browser(stack, scripts=[None], build=lambda _: http) as run):
        stream(stack, http.server_port, "turbo")
        assert forward == [("en", True)]*3 and reverse == [("ur", False)]
        silence = base64.b64encode(bytes(48000*4*3)).decode()
        assert run(raw=silence, rate=48000, srcTag="en", dstTag="ur", real=True) == [[]]
        cases = [ROUTES[1], ROUTES[6], FRESH[5], ROUTES[2], FRESH[6],
                 ("vi", "en", Path("private/sprint/vi.txt").read_text().strip()), ROUTES[3], FRESH[3]]
        failures, held, repeats, fallbacks = [], [], [], []
        for peak in (None, .006):
            for i,(src,dst,text) in enumerate(cases):
                x = at_rate(speech(stack.voice, src, text), 48000)
                if peak:
                    x *= peak/max(abs(x))
                end = 51 + np.flatnonzero(abs(x) > max(abs(x))*.003)[-1]//960
                raw = base64.b64encode(np.pad(x, 48000).tobytes()).decode()
                for candidate in ((i%2, 1-i%2) if src in selected else (1,)):
                    before = len(forward)
                    prior = len(rejected)
                    stages.clear()
                    with patch.object(stack, "turbo_for", selected if candidate else set()):
                        rows, = run(raw=raw, rate=48000, srcTag=src, dstTag=dst, real=True,
                                    label=stack.native.labels[dst], diagnose=True)
                    expected = [(stack.reg.codes["asr"][src], bool(candidate and src in selected))]
                    actual = forward[before:]
                    assert actual == expected or (
                        len(actual) == 2 and actual[0] == expected[0]
                        and actual[1] == (stack.reg.codes["asr"][src], False)
                    )
                    row, = rows
                    if len(rejected) > prior:
                        assert candidate and src in selected and rejected[-1] < -.8
                        if row.get("recognizer") == "small-fallback":
                            assert row.get("translated") and "voice" in stages
                            fallbacks.append((src,dst,peak,candidate))
                        else:
                            assert row.get("failure") == "I couldn't hear that clearly. Please repeat the phrase."
                            assert "voice" not in stages and "mt" not in stages
                            repeats.append((src,dst,peak,candidate))
                            continue
                    if "withheld" in row:
                        assert "voice" not in stages
                        held.append((src,dst,peak,candidate,row["withheld"]))
                        continue
                    if "failure" in row:
                        failures.append((src,dst,peak,candidate,row["failure"]))
                        continue
                    assert row["translated"] and row["text"]
                    endpoint = int(20*(row["end"]-end))
                    print(src, dst, peak, candidate, endpoint, stages,
                          round(row["ready"]-stages["server"]-row["decode"], 2),
                          round(row["transfer"], 2), round(row["decode"], 2), round(row["seconds"], 2),
                          round(row["ready"]+endpoint), flush=True)
        print("Explicit text-only warnings", held)
        print("Low-score repeat requests", repeats)
        print("Small fallback requests", fallbacks)
        assert len(forward) == 31 + len(fallbacks) and len(repeats) <= 4
        assert len(held) <= 6
        assert all((src,dst,reason) in {("en","ur","date"), ("ur","en","date")}
                   for src,dst,_,_,reason in held), held
        assert not failures, failures
        print("Verified forward dispatch and Small reverse", len(forward), len(reverse))


def main():
    start = perf_counter()
    build = microphone.build

    def instrument(stack, port):
        http = build(stack, port)
        serve = http.serve_forever

        def test():
            print("CLI startup ms", round((perf_counter()-start)*1000), flush=True)
            http.serve_forever = serve
            exercise(stack, http)

        http.serve_forever = test
        return http

    with patch.object(sys, "argv", ["v2v.product", *ARGS]), patch.object(microphone, "build", instrument):
        product.main()


if __name__ == "__main__":
    main()
