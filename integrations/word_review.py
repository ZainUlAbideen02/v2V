"""Render a private, offline difference view from generated trials only."""
import argparse
from difflib import SequenceMatcher
from html import escape
import json
from unicodedata import normalize

from integrations.neural_study import ROOT, LANGS


def compare(source, heard):
    a,b = source.split(), heard.split()
    def key(words):
        return [normalize("NFC", word).casefold() for word in words]
    source_parts, heard_parts = [], []
    for op,i,j,k,l in SequenceMatcher(None,key(a),key(b),autojunk=False).get_opcodes():
        for parts,words in [(source_parts,a[i:j]), (heard_parts,b[k:l])]:
            text = escape(" ".join(words))
            if text:
                parts.append(text if op=="equal" else f"<mark>{text}</mark>")
    return " ".join(source_parts), " ".join(heard_parts) or "<mark>No transcript</mark>"


def render(folder):
    rows = json.loads((folder/"scores.json").read_text())
    panel = [line.split("|") for line in (ROOT/"panel.txt").read_text().splitlines()]
    html = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; media-src 'self'; style-src 'unsafe-inline'">
<title>V2V · Word review</title><style>
body{max-width:840px;margin:auto;padding:24px;background:#f4f6f4;color:#183f37;font:16px/1.5 system-ui}
article{background:white;padding:18px;border-radius:16px;margin:16px 0}p{font-size:1.15rem;margin:.4rem 0}
mark{background:#ffebac;border-radius:3px}audio{display:block;margin:8px 0;max-width:100%}
small,a{color:#006658}nav{display:flex;gap:15px;flex-wrap:wrap}h2{margin-top:40px}</style>
<h1>Word review</h1><p>Compare the intended words with Whisper Small's transcript of the exact synthesis.
Yellow includes spelling, number formatting and punctuation. Listen to distinguish a voice mistake from a
recognition error. These clips use the app's original levels.</p><nav>"""
    html += "".join(f'<a href="#{lang}">{lang}</a>' for lang in LANGS)+"</nav>"
    for lang in LANGS:
        html += f'<h2 id="{lang}">{lang}</h2>'
        for r in rows:
            if r["lang"] != lang:
                continue
            source, heard = compare(panel[r["i"]][LANGS.index(lang)], r["heard"])
            audio = "" if r["missing"] else f'<audio controls preload="none" src="{escape(r["file"])}"></audio>'
            html += (f'<article><b>{1+r["i"]} · {escape(r["label"])}</b>{audio}'
                     f'<small>Written</small><p dir="auto">{source}</p>'
                     f'<small>Heard by Small</small><p dir="auto">{heard}</p></article>')
    (folder/"words.html").write_text(html)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run")
    folder = ROOT/parser.parse_args().run
    if folder.resolve().parent != ROOT.resolve():
        parser.error("Choose a private run name")
    render(folder)
