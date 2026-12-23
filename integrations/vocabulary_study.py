"""Paired offline speech recognition checks. No recording, playback or training."""
import argparse
from collections import Counter
import json
from statistics import median
from threading import Event
from time import perf_counter
import unicodedata

import numpy as np
import regex

from v2v.live import dev, edits, signal
from v2v.upgrade import Small
from v2v.vocabulary import recognize, guarded
from v2v.voice import Engine

# One fixed dictionary per language. Half the sentences contain none of its terms.
CASES = {
    "en": ("Zain, Kubernetes, PostgreSQL, Lahore", [
        ("Please call Zain tomorrow.", "Zain"),
        ("We use Kubernetes at work.", "Kubernetes"),
        ("The database runs on PostgreSQL.", "PostgreSQL"),
        ("She is flying to Lahore.", "Lahore"),
        ("Please call Jane tomorrow.", ""),
        ("We use containers at work.", ""),
        ("Do not delete the database.", ""),
        ("She has fifteen minutes.", ""),
    ]),
    "es": ("Lucía, Kubernetes, Zaragoza, GitHub", [
        ("Voy a llamar a Lucía.", "Lucía"),
        ("El equipo usa Kubernetes.", "Kubernetes"),
        ("Mañana vamos a Zaragoza.", "Zaragoza"),
        ("Sube el código a GitHub.", "GitHub"),
        ("Voy a llamar a mi hermana.", ""),
        ("El equipo usa dos servidores.", ""),
        ("Mañana vamos a la playa.", ""),
        ("No cambies el código.", ""),
    ]),
}


def words(text):
    return regex.findall(r"[\p{L}\p{M}\p{N}]+", unicodedata.normalize("NFC", text).casefold())


def generated():
    engine = Engine()
    try:
        for lang, (vocab, cases) in CASES.items():
            for text, term in cases:
                raw = b"".join(p for p, _, _ in engine.chunks(lang,text,Event()))
                x = np.frombuffer(raw,"<i2").astype("f") / 32768
                audio = np.interp(np.arange(0,len(x),engine.rate/16000),np.arange(len(x)),x).astype("f")
                yield lang, text, term, audio, vocab
    finally:
        engine.close()


def controls():
    # Intentionally unrelated hints. Never derive hints from a reference transcript.
    for r in dev("asr"):
        yield r["language"], r["transcript"], "", signal(r), "Kubernetes, PostgreSQL, GitHub"


def run(natural):
    model = Small()
    modes = ("plain","hints") if natural else ("plain","hints","guarded")
    totals = {k:Counter() for k in modes}
    timings = {k:[] for k in totals}
    try:
        for context in ("","Example"):
            recognize(model,np.zeros(16000,"f"),"en",context)
        for i,(lang, text, term, audio, vocab) in enumerate(controls() if natural else generated()):
            for mode in (list(totals) if i%2==0 else list(reversed(totals))):
                t = perf_counter()
                decode = guarded if mode == "guarded" else recognize
                hypothesis, _ = decode(model,audio,lang,vocab if mode != "plain" else "")
                timings[mode].append((perf_counter()-t)*1000)
                counts = totals[mode]
                ref, hyp = words(text), words(hypothesis)
                counts.update(cases=1, words=len(ref), errors=edits(ref,hyp),
                              opportunities=int(bool(term)), recovered=int(bool(term) and term.casefold() in hyp),
                              false_terms=sum(v.strip().casefold() in hyp and v.strip().casefold() not in ref
                                              for v in vocab.split(",")))
    finally:
        model.close()
    for mode,c in totals.items():
        c["median_ms"] = round(median(timings[mode]),1)
    print(json.dumps(totals))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dev",action="store_true")
    run(parser.parse_args().dev)
