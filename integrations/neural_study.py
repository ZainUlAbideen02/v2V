"""Private randomized manual listening and matched Small diagnostics."""
import base64
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
from html import escape
import json
from pathlib import Path
from secrets import SystemRandom
from threading import Event
from time import perf_counter
import wave

import numpy as np
import psutil

from v2v.meaning import listen
from v2v.native import Native
from v2v.neural import Voices
from v2v.profiles import Profiles
from integrations.recognition_study import score

SPEC = "ur=matcha,en=en-US/Eleanor,es=es-ES/Lucia,fr=fr-FR/Camille,de=de-DE/Lena,hi=hi-IN/Priya"
MAC = "en=en-GB,es=es-ES,fr=fr-FR,de=de-DE,hi=hi-IN"
LANGS = ("en", "es", "fr", "de", "hi", "ur")
ROOT = Path("private/neural")
RNG = SystemRandom()


def write(path, raw):
    with wave.open(str(path), "wb") as out:
        out.setparams((1, 2, 22050, 0, "NONE", ""))
        out.writeframes(raw)


def pair(folder, key, text, variants):
    RNG.shuffle(variants)
    players, labels = [], []
    # Match whole-utterance RMS without clipping either member.
    arrays = [np.frombuffer(raw, "<i2").astype(float) for _, raw in variants]
    levels = [np.sqrt(np.mean(x*x)) for x in arrays]
    level = min(2100, *(30000*r/max(abs(x)) for x, r in zip(arrays, levels)))
    for name, x, rms, (label, _) in zip("AB", arrays, levels, variants):
        filename = f"{key}-{name}.wav"
        write(folder/filename, np.rint(x*(level/rms)).astype("<i2").tobytes())
        players.append(f'<label>{name}<audio controls preload="none" src="{filename}"></audio></label>')
        labels.append(name+" · "+escape(label))
    return (f'<article>{"".join(players)}<details><summary>Reveal words and voices</summary>'
            f'<p dir="auto">{escape(text)}</p>{"<br>".join(labels)}</details></article>')


def page(folder, sections):
    html = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; media-src 'self'; style-src 'unsafe-inline'">
<title>V2V · Listening room</title><style>
body{max-width:760px;margin:auto;padding:24px;background:#eef3f1;color:#123d36;font:16px/1.5 system-ui}
article{background:white;padding:18px;border-radius:16px;margin:16px 0}label{display:inline-block;width:min(340px,100%)}
audio{display:block;margin:8px 0 14px;max-width:100%}summary,a{cursor:pointer;color:#006658}
nav{display:flex;gap:16px;flex-wrap:wrap}h2{margin-top:38px}p[dir]{font-size:1.3rem}</style>
<h1>V2V · Listening room</h1><p>Play one clip at a time. Write down what you heard, then choose A, B or a tie
before revealing each pair. Check numbers, names and endings. No ratings are saved.</p><nav>"""
    html += "".join(f'<a href="#{lang}">{lang}</a>' for lang in sections)+"</nav>"
    for lang, rows in sections.items():
        html += f'<h2 id="{lang}">{lang}</h2>'+''.join(rows)
    (folder/"index.html").write_text(html)


def main():
    folder = ROOT/datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    folder.mkdir()
    print(folder, flush=True)
    panel = [line.split("|") for line in (ROOT/"panel.txt").read_text().splitlines()]
    assert len(panel) == 20 and all(len(row) == len(LANGS) for row in panel)
    sections, records = {}, []
    with closing(Profiles("small")) as stack, closing(Native(MAC)) as mac:
        start = perf_counter()
        with closing(Voices(SPEC)) as neural:
            print("Neural load ms", round(1000*(perf_counter()-start)), flush=True)
            for lang, scripts in zip(LANGS, zip(*panel)):
                rows = sections[lang] = []
                for i, text in enumerate(scripts):
                    variants = []
                    engines = [None, neural] + ([mac] if lang in mac.labels and i < 3 else [])
                    for engine in engines:
                        label = engine.labels[lang] if engine else "eSpeak NG · "+stack.voice.profiles[lang]
                        start = perf_counter()
                        try:
                            raw = (engine.render(lang, text) if engine else
                                   b"".join(p for p, _, _ in stack.voice.chunks(lang, text, Event())))
                        except (RuntimeError, ValueError):
                            raw = b""
                        ms = (perf_counter()-start)*1000
                        file = f"raw-{len(records)}.wav"
                        if raw:
                            write(folder/file, raw)
                            variants.append((label, raw))
                        x = np.frombuffer(raw, "<i2")
                        records.append(dict(lang=lang, i=i, label=label, file=file, ms=ms,
                                            seconds=len(x)/22050, missing=int(not raw),
                                            rails=int(((x==32767)|(x==-32768)).sum())))
                    if len(variants) == len(engines):
                        rows.append(pair(folder, f"{lang}-{i}", text, variants[:2]))
                        if len(variants) == 3:
                            sections.setdefault("Mac-"+lang, []).append(
                                pair(folder, f"mac-{lang}-{i}", text, variants[1:]))
                print(lang, len(rows), "pairs", flush=True)
            print("Worker RSS MiB", [round(psutil.Process(w.process.pid).memory_info().rss/2**20, 1)
                                     for w in neural.workers], flush=True)
            # Isolated spoken-form experiments. Never route these strings to product translation.
            for i, (lang, original, expanded) in enumerate(json.loads((ROOT/"expansion.json").read_text())):
                clips = [(name, neural.render(lang, t)) for name, t in
                         (("Original", original), ("Expanded", expanded))]
                sections.setdefault("Pronunciation", []).append(pair(folder, f"extra-{i}", original, clips))
        page(folder, sections)
        (folder/"timings.json").write_text(json.dumps(records))
        for lang in LANGS:
            for label in dict.fromkeys(r["label"] for r in records if r["lang"] == lang):
                counts = Counter()
                group = [r for r in records if r["lang"] == lang and r["label"] == label]
                for r in group:
                    heard = ""
                    if not r["missing"]:
                        with wave.open(str(folder/r["file"])) as audio:
                            raw = audio.readframes(audio.getnframes())
                        heard, _ = listen(stack, dict(pcm=base64.b64encode(raw).decode(), rate=22050), lang)
                    text = panel[r["i"]][LANGS.index(lang)]
                    counts.update(score(text, heard, lang))
                    r["heard"] = heard
                print(lang, label, dict(counts), flush=True)
                (folder/"scores.json").write_text(json.dumps(records, ensure_ascii=False))


if __name__ == "__main__":
    main()
