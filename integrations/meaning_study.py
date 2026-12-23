"""Offline paired trials. Print aggregate measurements only, never phrase data."""
from collections import Counter, defaultdict
from copy import copy
import json
from threading import Event
from time import perf_counter

import numpy as np

from v2v.live import dev, errors, signal
from v2v.meaning import check, changes, resample
from v2v.microphone import interpret
from v2v.mt import chrf
from v2v.profiles import Profiles, translate
from v2v.vocabulary import recognize


class BeamTwo:
    def __init__(self, native):
        self.native = native

    def generate(self, *args, **kwargs):
        kwargs["beam_size"] = 2
        return self.native.generate(*args, **kwargs)


def pcm(x):
    return np.clip(np.rint(x*32768), -32768, 32767).astype("<i2").tobytes()


def synth(stack, lang, script):
    raw = b"".join(p for p, _, _ in stack.voice.chunks(lang, script, Event()))
    return resample(raw, stack.voice.rate)


def summary(times):
    return np.round(np.percentile(times, [50, 95])*1000).astype(int).tolist() if times else []


def score(counts, ref, hyp, lang):
    counts.update(errors(ref, hyp))
    counts.update(n=1, blank=int(not hyp), critical=int(bool(changes(ref, hyp, lang))))


def decoders(stack):
    models = {"greedy": stack.models["small"], "beam2": copy(stack.models["small"])}
    models["beam2"].model = BeamTwo(models["beam2"].model)
    return models


def quiet(stack):
    # Same scripts, low peak after quantization. No synthetic noise or clipping.
    models = decoders(stack)
    counts = defaultdict(Counter)
    for src, _, script in ROUTES:
        x = synth(stack, src, script)
        raw = pcm(x * (.006 / np.max(np.abs(x))))
        for mode, model in models.items():
            view = copy(stack)
            view.models = {"small": model}
            result = interpret(view, raw, src, src, False)
            score(counts[mode], script, result.get("source", ""), src)
    print("quiet", json.dumps(counts), flush=True)


def paired(stack):
    models = decoders(stack)
    targets = defaultdict(list)
    for row in dev("speech_translation"):
        targets[row["source_id"]].append(row)
    counts, times, pairs = defaultdict(Counter), defaultdict(list), defaultdict(list)
    for i, row in enumerate(dev("asr")):
        x, lang = signal(row), row["language"]
        if not 3200 <= len(x) <= 240000 or np.max(np.abs(x)) < .003:
            continue
        refs = targets[row["source_id"]]
        assert len(refs)==2 and all(r["language"]==lang for r in refs)
        for mode in list(models)[::1 if i%2 else -1]:
            view = copy(stack)
            view.models = {"small": models[mode]}
            raw = pcm(x)
            start = perf_counter()
            result = interpret(view, raw, lang, refs[0]["target_language"], True)
            elapsed = perf_counter()-start
            hyp = result.get("source", "")
            other = translate(stack.mt, hyp, lang, refs[1]["target_language"], retry=True)["text"] if hyp else ""
            for group in (lang, "all"):
                key = mode + "/" + group
                times[key].append(elapsed)
                score(counts[key], row["transcript"], hyp, lang)
                outputs = (result.get("target", ""), other)
                counts[key].update(mt_blank=outputs.count(""), voice=int(bool(result.get("pcm"))))
                pairs[key].extend((t, r["translation"]) for t,r in zip(outputs, refs))
    for key, c in counts.items():
        print(key, json.dumps(dict(c, chrf=chrf(pairs[key]), ms=summary(times[key]))), flush=True)


# Original synthetic probes. The references are used only for scoring.
ROUTES = [
    ("en","es","The meeting starts tomorrow at five."),
    ("en","ur","The train leaves at seven tomorrow."),
    ("es","fr","No compres cinco kilos de arroz."),
    ("fr","es","Le train part demain à huit heures."),
    ("de","fr","Bitte rufen Sie Maria morgen an."),
    ("es","de","La estación está cerca del parque."),
    ("ur","en","آج موسم بہت اچھا ہے۔"),
    ("en","fr","Do not buy fifteen kilograms of rice."),
    ("fr","de","Je ne veux pas de café."),
    ("en","es","Please call Jane tomorrow."),
]
EXTRA = {"as":"আজি বতৰ ভাল।", "eu":"Egun on, zer moduz zaude?",
         "haw":"Aloha kakahiaka.", "la":"Salve, amice.", "mi":"Kia ora e hoa.",
         "mt":"Bonġu, kif inti?", "te":"ఈ రోజు వాతావరణం బాగుంది.",
         "tk":"Salam, ýagdaýyň nähili?", "tt":"Хәерле иртә, дустым."}


def synthetic(stack):
    times, delays, counts = [], [], Counter()
    for src,dst,script in ROUTES:
        raw = pcm(synth(stack, src, script))
        start = perf_counter()
        result = interpret(stack, raw, src, dst, True)
        times.append(perf_counter()-start)
        hyp = result.get("source", "")
        score(counts, script, hyp, src)
        if not result.get("target"):
            print(src, dst, "forward failed")
            continue
        start = perf_counter()
        answer = check(stack, result)
        delays.append(perf_counter()-start)
        counts.update(voice=int(bool(answer["heard"])), reverse=int(bool(answer["back"])))
        print(src, dst, "first edits", errors(script,hyp)["word_edits"],
              "initial cues", changes(script,hyp,src), "check cues", answer["flags"],
              "voice", bool(answer["heard"]), "reverse", bool(answer["back"]), flush=True)
    print("generated", json.dumps(counts), summary(times), summary(delays), flush=True)
    for lang, script in EXTRA.items():
        try:
            result = interpret(stack, pcm(synth(stack, lang, script)), lang, lang, True)
            answer = check(stack, result) if result.get("target") else {}
            print(lang, "words/edits", len(script.split()), errors(script,result.get("source",""))["word_edits"],
                  "output", bool(result.get("pcm")), "reheard", bool(answer.get("heard")), flush=True)
        except (ValueError, RuntimeError, TimeoutError, BufferError):
            print(lang, "unavailable")


def context(stack):
    model = stack.models["small"]
    counts = defaultdict(Counter)
    # Each pair is a fresh synthetic session. Only the first ASR goes in the prompt.
    for lang, previous, script, term, rejected in [
        ("en","Please call Zain.","Actually call Jane instead.","jane","zain"),
        ("en","Please call Jane.","Please call Jane tomorrow.","jane","zain"),
        ("en","I need fifteen bottles.","No, I need fifty bottles.","fifty","fifteen"),
        ("en","Call Maria.","Do not call Maria.","not",""),
        ("en","Very good.","Very very good.","very",""),
        ("es","Llama a Lucía.","No llames a Lucía.","no",""),
        ("es","Compra cinco kilos.","Mejor compra dos kilos.","dos","cinco"),
        ("es","Vamos a Madrid.","Vamos a Madrid mañana.","madrid",""),
    ]:
        prior = model(synth(stack, lang, previous), lang)[0]
        audio = synth(stack, lang, script)
        for key, hint in (("plain",""), ("prior",prior)):
            text = recognize(model, audio, lang, hint)[0]
            score(counts[key], script, text, lang)
            counts[key].update(missing=int(text.casefold().count(term)<script.casefold().count(term)),
                               false_terms=int(bool(rejected) and rejected in text.casefold()))
    print("context", json.dumps(counts))


if __name__ == "__main__":
    stack = Profiles("small")
    try:
        synthetic(stack)
        paired(stack)
        context(stack)
        quiet(stack)
    finally:
        stack.close()
