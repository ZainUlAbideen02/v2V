"""Matched browser capture. Run with --real for local ASR and translation."""
import argparse
import base64
from collections import Counter, defaultdict
from contextlib import contextmanager
import json
import os
from pathlib import Path
import subprocess
from threading import Event, Thread
from types import SimpleNamespace

import numpy as np
import regex

from integrations.meaning_study import ROUTES
from v2v.languages import Registry
from v2v.live import errors
from v2v.meaning import changes
from v2v.microphone import build
from v2v.profiles import Profiles
from v2v.voice import Engine

RATES = (16000, 44100, 48000)
FRESH = [
    ("es","de","No, necesito tres botellas de agua."),
    ("en","fr","Please tell Maria to call me tomorrow."),
    ("fr","es","Il reste quatre minutes."),
    ("de","es","Ich brauche keine Milch."),
    ("en","de","Yes."),
    ("en","fr","Call Jane. No, call James."),
    ("ur","en","مجھے پانی چاہیے۔"),
    ("en","es","Wait, wait, wait for me."),
    ("es","fr","La cita es mañana a las cinco."),
]


# Reserved until the detector and gain rules are fixed.
HOLDOUT = [
    ("en","es","My brother is coming on Thursday."),
    ("es","fr","Quedan dos entradas para mañana."),
    ("fr","de","Le prix est de dix euros."),
    ("de","fr","Bitte warten Sie hier."),
    ("ur","en","یہ میرا گھر ہے۔"),
    ("en","de","No, not today. Tomorrow."),
]


def baseline():
    for rev in ("a194c197b2276bb971dd762e92f1f941e8610b6a","c733447f6f1dc8a4f8efd15d708ec8b26d6ec3d1"):
        old = subprocess.run(["git","show",rev+":v2v/web/mic.js"],capture_output=True)
        if old.returncode == 0:
            return old.stdout.decode()
    raise RuntimeError("Fetch reviewed microphone history first")


@contextmanager
def browser(stack, *, scripts=None, build=build):
    env = os.environ.copy()
    modules = Path.home()/".cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules"
    if (modules/"playwright").is_dir():
        env["NODE_PATH"] = str(modules)
        env["PATH"] = str(modules.parent/"bin") + os.pathsep + env["PATH"]
    http = build(stack)
    worker = Thread(target=http.serve_forever)
    worker.start()
    try:
        with subprocess.Popen(["node","integrations/capture_browser.cjs",
                               f"http://127.0.0.1:{http.server_port}"],env=env,
                              text=True,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as proc:
            def run(**kwargs):
                print(json.dumps(kwargs),file=proc.stdin,flush=True)
                line = proc.stdout.readline()
                if not line:
                    raise RuntimeError("Chrome exited before returning metrics")
                return json.loads(line)
            run(scripts=scripts or [baseline(),Path("v2v/web/mic.js").read_text()])
            yield run
            proc.stdin.close()
            assert proc.wait(timeout=15)==0
    finally:
        http.shutdown()
        worker.join()
        http.server_close()


def speech(engine, src, script):
    raw = b"".join(p for p,_,_ in engine.chunks(src,script,Event()))
    return np.frombuffer(raw,"<i2").astype("f")/32768


def at_rate(audio, rate):
    # Simulate upstream device sampling. The page does its own real 16 kHz conversion.
    return np.interp(np.arange(round(len(audio)*rate/22050))*22050/rate,
                     np.arange(len(audio)),audio).astype("f")


def negatives(rate):
    rng = np.random.default_rng(42)
    t = np.arange(3*rate)/rate
    yield "silence", t*0
    yield "hum", .008*np.sin(2*np.pi*100*t)
    yield "fan", .001*np.sin(2*np.pi*130*t)+rng.normal(0,.0002,len(t))
    spikes = np.zeros(len(t))
    spikes[::rate//4] = .25
    yield "clicks", spikes
    keys = np.zeros(len(t))
    for i in range(0,2*rate,rate//7):
        n = rate//25
        keys[i:i+n] = rng.normal(0,.035,n)*np.exp(-t[:n]*130)
    yield "keys", keys
    noise = rng.normal(0,1,len(t))
    yield "varying", noise*(.0002+.002*np.sin(5*t)**2)
    yield "noise-step", noise*np.where(t>1.5,.006,.0002)


def trial(run, wave, rate, real, src="en", dst="es"):
    padded = np.pad(wave.astype("<f4"),rate)
    raw = base64.b64encode(padded.tobytes()).decode()
    return run(raw=raw,rate=rate,srcTag=src,dstTag=dst,real=real)


def measure(rows, wave, rate, script, src, metrics, delays, real):
    step = rate//50
    activity = np.flatnonzero(np.abs(wave)>np.max(np.abs(wave))*.003)
    start, end = 50+activity[0]//step, 50+activity[-1]//step+1
    metrics["cases"] += 1
    if rows:
        onset, tail = rows[0]["start"]>start, rows[-1]["end"]<end
        metrics["onset_loss"] += int(onset)
        metrics["tail_loss"] += int(tail)
        metrics["extra"] += len(rows)-1
        metrics["duplicate"] += sum(a["end"]>b["start"] for a,b in zip(rows,rows[1:]))
        metrics["complete" if not onset and not tail and len(rows)==1 else "partial"] += 1
        if real and rows[-1]["translated"]:
            delays.append((rows[-1]["end"]-end)*20+rows[-1]["ms"])
    else:
        metrics["dropped"] += 1
    if real:
        hyp = " ".join(r["text"] for r in rows).strip()
        metrics.update(errors(script,hyp))
        metrics["blank"] += int(not hyp)
        metrics["translated"] += int(bool(rows) and all(r["translated"] for r in rows))
        metrics["critical"] += int(bool(changes(script,hyp,src)))
        words = r"[\p{L}\p{M}\p{N}]+"
        ref = regex.findall(words,script.casefold())
        got = regex.findall(words,hyp.casefold())
        for side,index in (("first",0),("last",-1)):
            metrics[side+"_miss"] += int(not got or got[index]!=ref[index])


def transitions(engine):
    def trim(text):
        x = speech(engine,"en",text)
        nonzero = np.flatnonzero(np.abs(x)>.0001)
        return x[nonzero[0]:nonzero[-1]+1]

    a,b = "Do not call Jane.", "Call Maria instead."
    first, second = trim(a), trim(b)
    yield "soft-start", a+" "+b, np.concatenate((
        first*(.006/max(abs(first))),np.zeros(5512),second))
    yield "soft-tail", a+" "+b, np.concatenate((
        first,np.zeros(5512),second*(.006/max(abs(second)))))
    # Keep the final correction across the former hard split. All preceding
    # sentences have short, equal gaps. No source waveform is time stretched.
    texts = ["We need the train tickets for tomorrow.", "The meeting starts at five.",
             "Bring some water for the journey.", "I will call you later.",
             "Please meet us at the station.", "Do not forget the tickets."]
    pieces = [trim(t) for t in texts]
    gap = (int(11.15*22050)-sum(map(len,pieces)))//len(pieces)
    assert 0 < gap < .5*22050
    final = "Actually the train leaves at seven."
    yield "split"," ".join(texts+[final]),np.concatenate(
        [x for piece in pieces for x in (piece,np.zeros(gap))]+[trim(final)])


def report(real, group):
    if real:
        stack = Profiles("small")
    else:
        tags = {lang:lang for pair in ROUTES+FRESH+HOLDOUT for lang in pair[:2]}
        stack = SimpleNamespace(reg=Registry(tags,tags,{}),voice=Engine())
    stats, delays = defaultdict(Counter), defaultdict(list)
    try:
        with browser(stack) as run:
            if not real:
                for rate in RATES:
                    for kind,wave in negatives(rate):
                        for mode,rows in zip(("old","new"),trial(run,wave,rate,False)):
                            stats[mode+"/noise"]["cases"] += 1
                            if rows:
                                stats[mode+"/noise"][kind] += len(rows)
            if group=="edges":
                for kind,script,wave in transitions(stack.voice):
                    for rate in ([48000] if real else RATES):
                        x = at_rate(wave,rate)
                        for mode,rows in zip(("old","new"),trial(run,x,rate,real,"en","fr")):
                            key = mode+"/"+kind
                            measure(rows,x,rate,script,"en",stats[key],delays[key],real)
            cases = {"original":ROUTES,"fresh":FRESH,"edges":[],"holdout":HOLDOUT}[group]
            for i,(src,dst,script) in enumerate(cases):
                original = speech(stack.voice,src,script)
                for rate in ([RATES[i%3]] if real else RATES):
                    base = at_rate(original,rate)
                    for level in (None,.012,.006):
                        wave = base if level is None else base*(level/np.max(np.abs(base)))
                        response = trial(run,wave,rate,real,src,dst)
                        for mode,rows in zip(("old","new"),response):
                            key = f"{mode}/{level or 'normal'}"
                            measure(rows,wave,rate,script,src,stats[key],delays[key],real)
            for key, counts in sorted(stats.items()):
                if delays[key]:
                    counts["ready_ms"] = np.round(np.percentile(delays[key],[50,95])).astype(int).tolist()
                print(key,json.dumps(counts),flush=True)
            validate(stats,real,group)
    finally:
        if real:
            stack.close()
        else:
            stack.voice.close()


def validate(stats,real,group):
    if not real:
        assert sum(stats["new/noise"].values())==stats["new/noise"]["cases"]==21
    for key,c in stats.items():
        if not key.startswith("new/") or key=="new/noise":
            continue
        assert c["complete"]==c["cases"] and c["extra"]==0, key
        if real:
            assert not c["blank"] and c["translated"]==c["cases"], key
            old = stats[key.replace("new/","old/")]
            for metric in ("word_edits","critical"):
                assert c[metric]<=old[metric], (key,metric)
            if key.endswith("normal"):
                # Bound a latency regression independently of absolute CPU speed.
                assert c["ready_ms"][0] < old["ready_ms"][0]+300
            elif key.endswith(("0.006","0.012")):
                assert c["word_edits"]<old["word_edits"]


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--real",action="store_true")
    parser.add_argument("--group",choices=["original","fresh","edges","holdout"],default="original")
    opts = parser.parse_args()
    report(opts.real,opts.group)
