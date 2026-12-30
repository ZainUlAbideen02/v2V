"""Generate a private offline panel and compare matched worker settings serially."""
import base64
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
from html import escape
import json
from pathlib import Path
import sys
from time import perf_counter
from unittest.mock import patch
import wave

import numpy as np
import psutil

from integrations.neural_study import LANGS, ROOT, SPEC, pair, write
from integrations.recognition_study import score
from v2v import neural
from v2v.meaning import listen
from v2v.profiles import Profiles, translate


def previous(pipe, kind, bindings):
    sys.path.insert(0, str(Path("private/neural/runtime").resolve()))
    import onnxruntime as ort
    create = ort.InferenceSession

    def session(path, sess_options, **kwargs):
        sess_options.intra_op_num_threads = 3
        sess_options.enable_cpu_mem_arena = False
        return create(path, sess_options=sess_options, **kwargs)

    with patch.object(ort, "InferenceSession", session):
        neural.serve(pipe, kind, bindings)


def generate(folder, panel):
    rows = []
    with patch.object(neural, "serve", previous):
        control = neural.Voices(SPEC)
    with closing(control), closing(neural.Voices(SPEC)) as candidate:
        for lang, scripts in zip(LANGS, zip(*panel)):
            samples = [[], []]
            peaks = [0, 0]
            for i, text in enumerate(scripts):
                for j in (i%2, 1-i%2):
                    engine = (control, candidate)[j]
                    start = perf_counter()
                    raw = engine.render(lang, text)
                    samples[j].append((perf_counter()-start)*1000)
                    pid = engine.routes[lang].process.pid
                    peaks[j] = max(peaks[j], psutil.Process(pid).memory_info().rss//2**20)
                    values = np.frombuffer(raw, "<i2")
                    assert len(values) and np.max(abs(values.astype(float))) < 32767
                    file = f"raw-{lang}-{i}-{j}.wav"
                    write(folder/file, raw)
                    rows.append(dict(lang=lang, i=i, arm=j, file=file, ms=samples[j][-1],
                                     seconds=len(values)/22050))
            print(lang, "first", np.round(np.array(samples)[:,0]), "rest",
                  np.round(np.percentile(np.array(samples)[:,1:], [50,95], axis=1)), peaks, flush=True)
    (folder/"results.json").write_text(json.dumps(rows))
    return rows


def read(path):
    with wave.open(str(path)) as f:
        assert f.getparams()[:3] == (1, 2, 22050)
        return f.readframes(f.getnframes())


def evaluate(folder, panel, rows, stack):
    sections = {}
    prior = ROOT/"20261227T091455Z"
    originals = {(r["lang"],r["i"]):r for r in json.loads((prior/"scores.json").read_text())
                 if r["label"].startswith("eSpeak")}
    for lang, scripts in zip(LANGS, zip(*panel)):
        articles = sections[lang] = []
        stats = [Counter(), Counter()]
        same = 0
        for i, text in enumerate(scripts):
            group = sorted((r for r in rows if r["lang"] == lang and r["i"] == i),
                           key=lambda r:r["arm"])
            a, b = [read(folder/r["file"]) for r in group]
            same += a == b
            for j, raw in enumerate((a,b)):
                if not j or a != b:
                    heard, _ = listen(stack, dict(pcm=base64.b64encode(raw).decode(), rate=22050), lang)
                group[j]["heard"] = heard
                stats[j].update(score(text, heard, lang))
            old = originals[lang,i]
            label = "QnVoice Matcha" if lang == "ur" else "KittenTTS 2 Mini"
            articles.append(pair(folder, f"{lang}-{i}", text, [(old["label"], read(prior/old["file"])),
                                                               (label,b)]))
        print(lang, "identical", same, *map(dict, stats), flush=True)
    (folder/"scores.json").write_text(json.dumps(rows, ensure_ascii=False))
    return sections


def main():
    panel = [line.split("|") for line in (ROOT/"panel.txt").read_text().splitlines()]
    assert len(panel)==20 and all(len(line)==len(LANGS) for line in panel)
    folder = ROOT/datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    folder.mkdir()
    print(folder, flush=True)
    rows = generate(folder, panel)
    with closing(Profiles("small")) as stack:
        sections = evaluate(folder, panel, rows, stack)
        reserved = json.loads(Path("private/sprint/reserved.json").read_text())
        for src,dst in (("en","ur"),("ur","en"),("es","fr"),("fr","de"),("de","es")):
            items = sections[f"{src}-{dst}"] = []
            for row in reserved:
                output = translate(stack.mt, row[src], src, dst, retry=True)["text"]
                items.append(f'<article><p dir="auto">{escape(row[src])}</p>'
                             f'<p dir="auto">{escape(output) or "(missing)"}</p></article>')
    html = Path("integrations/ratings.html").read_text()
    links = "".join(f'<option>{k}</option>' for k in sections)
    content = "".join(f'<section hidden id="{k}">{"".join(items)}</section>' for k,items in sections.items())
    (folder/"index.html").write_text(html.replace("<!--options-->", links).replace("<!--rows-->", content))


if __name__ == "__main__":
    main()
