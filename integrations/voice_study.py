"""Local comparison. Read ignored, synthetic-only scripts and write a new private player."""
import base64
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
from html import escape
import json
from pathlib import Path
from threading import Event
from time import perf_counter
import wave

import numpy as np
import psutil

from v2v.live import errors
from v2v.meaning import check
from v2v.native import Native
from v2v.profiles import Profiles
from v2v.voice import Engine


def main():
    root = Path("private/natural")
    folder = root / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    folder.mkdir()
    original = json.loads(Path("private/voice-review-d234609/verification.json").read_text())
    fresh = json.loads((root/"fresh.json").read_text())
    spec = ",".join(row["code"]+"="+row["tag"] for row in original)
    cases = [(group, r["code"], r["script"] if group == "prior" else fresh[r["code"]])
             for group in ("prior", "fresh") for r in original]
    rows = []
    labels = {}
    for backend in ("eSpeak NG", "macOS"):
        start = perf_counter()
        with closing(Engine() if backend == "eSpeak NG" else Native(spec)) as engine:
            if isinstance(engine, Native):
                labels = engine.labels

            def render(lang, text):
                if isinstance(engine, Native):
                    return engine.render(lang, text)
                return b"".join(p for p, _, _ in engine.chunks(lang, text, Event()))

            render(*cases[0][1:])
            print(backend, "cold ms", round(1000*(perf_counter()-start)))
            for i, (group, lang, text) in enumerate(cases):
                start = perf_counter()
                raw = render(lang, text)
                ms = 1000*(perf_counter()-start)
                x = np.frombuffer(raw, "<i2").astype(float)
                assert len(x) and abs(x).max() > 100
                filename = f"{i}-{len(rows)//len(cases)}.wav"
                with wave.open(str(folder/filename), "wb") as out:
                    out.setparams((1, 2, 22050, 0, "NONE", ""))
                    out.writeframes(raw)
                rows.append(dict(group=group, lang=lang, backend=backend, file=filename,
                                 rate=22050, ms=ms, seconds=len(x)/22050,
                                 rails=int(((x >= 32767) | (x <= -32768)).sum()),
                                 rms=float(np.sqrt(np.mean(x*x))/32768)))
            warm = []
            for _, lang, text in cases:
                start = perf_counter()
                render(lang, text)
                warm.append(1000*(perf_counter()-start))
            print("Warm repeat ms", np.percentile(warm, [50, 95]))
            worker = psutil.Process(engine.process.pid).memory_info().rss if isinstance(engine, Native) else 0
            print("RSS MiB parent, worker", *(round(n/2**20, 1) for n in
                                                (psutil.Process().memory_info().rss, worker)))
    page = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; media-src 'self'; style-src 'unsafe-inline'">
<title>V2V · Voice review</title><style>
body{margin:5vh auto;max-width:740px;padding:1rem;background:#f4f6f2;color:#123734;font:17px system-ui}
section{padding:1rem;margin:1rem 0;border-radius:1rem;background:white}
label{display:inline-block;width:min(100%,340px)}audio{display:block;max-width:100%;margin:.5rem 0}
small{color:#39685c}</style><h1>Voice review</h1>
<p>Compare pronunciation, pauses and meaning. Play one clip at a time. Actual app levels.</p>"""
    with closing(Profiles("small")) as stack:
        for i, (group, lang, text) in enumerate(cases):
            page += f'<section><small>{group} · {lang}</small><p dir="auto">{escape(text)}</p>'
            for row in rows[i::len(cases)]:
                with wave.open(str(folder/row["file"])) as audio:
                    raw = audio.readframes(audio.getnframes())
                result = check(stack, dict(id="a"*32, src=lang, dst=lang, source=text, target=text,
                                           rate=22050, pcm=base64.b64encode(raw).decode()))
                row.update(errors(text, result["heard"]), blank=int(not result["heard"]))
                label = row["backend"] if row["backend"] == "eSpeak NG" else labels[lang]
                page += f'<label>{escape(label)}<audio controls preload="none" src="{row["file"]}"></audio></label>'
            page += "</section>"
    (folder/"index.html").write_text(page)
    (folder/"results.json").write_text(json.dumps(rows, indent=2))
    print(folder)
    for backend in ("eSpeak NG", "macOS"):
        for group in ("prior", "fresh", "all"):
            part = [r for r in rows if r["backend"] == backend and group in ("all", r["group"])]
            counts = Counter()
            for r in part:
                counts.update({k:r[k] for k in ("word_edits", "words", "blank", "rails", "seconds")})
            print(backend, group, counts, "ms", np.percentile([r["ms"] for r in part], [50,95]))


if __name__ == "__main__":
    main()
