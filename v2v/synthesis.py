"""Isolated real synthesis comparisons. No device access unless demo --play."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
import io
import json
from pathlib import Path
from threading import Event as Stop
import time
import uuid
import wave

import numpy as np

from .acquire import atomic, encode, sha
from .live import Event, inside
from .measure import millis, read, save
from .metrics import percentile
from .voice import DATA, LIB, RATE, Engine, Speech, Sink

CONFIG = dict(engine="eSpeak NG 1.52.0", device="cpu", threads=1, warmups=1,
              precision="PCM16", rate=RATE, seed=None, data=DATA, library=LIB,
              callback_request_ms=40, startup_ms=80, capacity_ms=500, group_ms=250,
              threshold=328, replay_workers=8)
# Original whole phrase commits. No inferred word boundaries within a span.
FIXTURES = {
    "en": ["Hello!", "Mina, Mina.", "It is fifteen, sorry, fifty kilograms.",
           "Can we walk along the river after the meeting on Friday morning?"],
    "ur": ["سلام۔", "مینا، مینا۔", "پندرہ نہیں، پچاس کلوگرام۔",
           "کیا ہم جمعہ کی صبح ملاقات کے بعد دریا کے کنارے چل سکتے ہیں؟"],
    "vi": ["Xin chào!", "Mina, Mina.", "Mười lăm, xin lỗi, năm mươi ki-lô-gam.",
           "Chúng ta có thể đi dọc bờ sông sau cuộc họp sáng thứ sáu không?"],
    "es": ["¡Hola!", "Mina, Mina.", "Quince, perdón, cincuenta kilos.",
           "¿Podemos caminar junto al río después de la reunión del viernes por la mañana?"],
}


def fixture(lang: str, key: str, long=False) -> list[dict]:
    phrases = ["The water is calm today."]*41 if long else FIXTURES[lang]
    result = []
    for i,text in enumerate(phrases):
        ms = i*(1500 if long else 120)
        result.append(asdict(Event(key,key+"/1",i+1,"commit",ms,1000,lang,"fixture-v1",
                                   ms,text=text,span=f"{key}/1/{i+1}")))
    end = result[-1]["ms"]+100
    result.append(asdict(Event(key,key+"/1",len(result)+1,"finish",end,1000,lang,
                               "fixture-v1",end)))
    return result


def replay_inputs(quick: bool):
    prior = json.loads(Path("reports/phase-4/summary.json").read_bytes())
    data = read("mt",prior["meta"]["run"])
    if sha(encode(data))!=prior["trace_sha256"] or data["meta"]["quick"]:
        raise ValueError("unverified translation trace")
    jobs, seen = [], set()
    skipped = 0
    for row in data["records"]:
        mode = row["group"].split("/")[0]
        if mode not in ("agreement","replay"):
            continue
        inputs = [e for e in row["events"] if e["kind"] in ("commit","finish")]
        lang = inputs[-1]["lang"]
        if len(inputs)<2 or row["metrics"]["conflicts"]:
            skipped += 1
            continue
        if quick and (mode,lang) in seen:
            continue
        seen.add((mode,lang))
        jobs.append(("replay",lang,inputs))
    registry_sha = sha(Path("v2v/languages.py").read_bytes())
    return dict(CONFIG,registry_sha256=registry_sha,mt_run=prior["meta"]["run"],mt_sha256=prior["trace_sha256"],
                unavailable_commits=skipped),jobs


def path_for(ticket: str) -> Path:
    if len(ticket)!=32 or uuid.UUID(ticket).hex!=ticket:
        raise ValueError("bad audio id")
    return inside(Path("private"),f"phase-5/audio/{ticket}.wav")


def store_audio(pcm: bytes) -> tuple[str,str]:
    blob = io.BytesIO()
    with wave.open(blob,"wb") as f:
        f.setparams((1,2,RATE,0,"NONE",""))
        f.writeframes(pcm)
    ticket = uuid.uuid4().hex
    atomic(path_for(ticket),blob.getvalue())
    return ticket,sha(pcm)


def decode(ticket: str) -> bytes:
    with wave.open(str(path_for(ticket)),"rb") as f:
        if (f.getnchannels(),f.getsampwidth(),f.getframerate())!=(1,2,RATE):
            raise ValueError("unexpected format")
        if not 0<f.getnframes()<=RATE*240:
            raise ValueError("unexpected duration")
        pcm = f.readframes(f.getnframes())
        if len(pcm)!=2*f.getnframes():
            raise ValueError("truncated PCM")
        return pcm


def metrics(row: dict, pcm: bytes) -> dict:
    audio = row["events"][:-1]
    xs = np.frombuffer(pcm,"<i2").astype(np.int32)
    loud = np.flatnonzero(np.abs(xs)>=CONFIG["threshold"])
    if not len(loud) or not audio:
        raise ValueError("unexpected silent output")
    start = row["requests"][0]
    first = next(e for e in audio if e["offset"]+e["frames"]>loud[0])
    times = [e["produced_ms"] for e in audio]
    intervals = [b-a for a,b in zip(times,times[1:])] or [0.]
    duration = len(xs)*1000/RATE
    compute = sum(e["active_ms"] for e in audio)
    groups = [e["spans"] for i,e in enumerate(audio) if not i or
              e["spans"]!=audio[i-1]["spans"]]
    spans = [s for group in groups for s in group]
    intended = [e["span"] for e in row["inputs"] if e["kind"]=="commit"]
    sink = row["sink"]
    usable = max(first["produced_ms"],sink["playable"])
    return dict(samples=len(xs),duration_ms=duration,compute_ms=compute,rtf=compute/duration,
                elapsed_ms=row["elapsed"],commits=len(intended),phrases=len(groups),
                missing=len(set(intended)-set(spans)),repeated=len(spans)-len(set(spans)),
                clipped=int(((xs==-32768)|(xs==32767)).sum()),peak=int(np.abs(xs).max()),
                first_pcm_ms=times[0]-start,first_nonsilent_ms=first["produced_ms"]-start,
                lead_ms=int(loud[0])*1000/RATE,first_playable_ms=sink["playable"]-start,
                startup_ms=usable-row["inputs"][0]["ms"],
                early=int(usable<row["inputs"][-1]["ms"]),chunks=len(times),
                interval_p50_ms=percentile(intervals,.5),interval_p95_ms=percentile(intervals,.95),
                backlog_ms=sink["high"]*1000/RATE,underflow_ms=sink["underflow"],
                intentional_pause_ms=sink["intentional"],
                longest_gap_ms=sink["longest"],pressure_ms=sink["wait"],
                consumed=sink["consumed"],discarded=sink["discarded"],pending=sink["pending"],
                cancel_ms=row.get("cancel_ms"),arrival_late_ms=max(row["lateness"]))


def trial(engine: Engine, mode: str, lang: str, inputs: list[dict]) -> dict:
    key = inputs[0]["stream"]
    stream = Speech(engine,key,lang,"grouped" if mode=="grouped" else "small")
    paced = mode in ("paced","interrupt")
    sink = Sink(key+"/1",paced)
    events, requests, lateness = [], [], []
    pcm = bytearray()
    cancelled = None

    def accept(packets):
        nonlocal cancelled
        for e,chunk in packets:
            if e["kind"]=="failure":
                raise RuntimeError("synthesis failed")
            events.append(e)
            if chunk:
                pcm.extend(chunk)
                sink.enqueue(e,stream.elapsed(),stream.stop,e["source_end"] if mode=="paced" else 0.)
                if mode=="interrupt" and stream.offset>=RATE*0.6:
                    tick = millis()
                    events.extend(stream.cancel())
                    sink.cancel(stream.elapsed())
                    packets.close()
                    cancelled = millis()-tick
                    return

    try:
        for e in inputs:
            while stream.pending and stream.deadline<e["ms"]:
                time.sleep(max(0,stream.deadline-stream.elapsed())/1000)
                requests.append(stream.elapsed())
                accept(stream.tick())
            time.sleep(max(0,e["ms"]-stream.elapsed())/1000)
            lateness.append(max(0,stream.elapsed()-e["ms"]))
            if e["kind"]=="commit":
                if stream.mode=="small" or stream.pending:
                    requests.append(stream.elapsed())
                accept(stream.push(e))
            elif e["kind"]=="finish":
                if stream.pending:
                    requests.append(stream.elapsed())
                accept(stream.flush())
            else:
                raise ValueError("unexpected input")
            if cancelled is not None:
                break
        if cancelled is None:
            sink.drain(stream.elapsed())
        elapsed = stream.elapsed()
    finally:
        stream.close()
    ticket,digest = store_audio(pcm)
    if decode(ticket)!=pcm:
        raise ValueError("PCM round trip failed")
    row = dict(group=f"{mode}/{lang}",key=key,inputs=inputs,events=events,
               requests=requests,lateness=lateness,elapsed=elapsed,ticket=ticket,pcm_sha256=digest,
               sink={k:getattr(sink,k) for k in ("playable","tail","high","underflow","longest",
                                                 "wait","intentional","consumed","pending","discarded")})
    if cancelled is not None:
        row["cancel_ms"] = cancelled
    row["metrics"] = metrics(row,pcm)
    return row


def originals(quick: bool):
    for lang in FIXTURES:
        for mode in ("small","grouped"):
            yield mode,lang,fixture(lang,mode+"-"+lang)
    # A single long approved span lets interruption discard pending PCM.
    items = fixture("en","interrupt")
    items[0]["text"] = FIXTURES["en"][-1]
    yield "interrupt","en",[items[0],items[-1]]
    if not quick:
        yield "paced","en",fixture("en","paced",long=True)


def run(quick=False):
    cfg, jobs = replay_inputs(quick)
    start = millis()
    engine = Engine()
    load = millis()-start
    try:
        tick = millis()
        list(engine.chunks("en","Ready.",Stop()))
        warm = millis()-tick
        trials = []
        for job in originals(quick):
            trials.append(trial(engine,*job))
            print(json.dumps({"completed":len(trials),"group":trials[-1]["group"]}),flush=True)
        with ThreadPoolExecutor(max_workers=CONFIG["replay_workers"]) as pool:
            for result in pool.map(lambda job: trial(engine,*job),jobs):
                trials.append(result)
                if len(trials)%20==0:
                    print(json.dumps({"completed":len(trials)}),flush=True)
        return save("tts",cfg,trials,load,warm,quick)
    finally:
        engine.close()


def demo(args):
    lang = args.target or "es"
    if lang not in FIXTURES:
        raise ValueError("no reviewed demo fixture")
    engine = Engine()
    try:
        row = trial(engine,"small",lang,fixture(lang,"demo"))
        if args.play:
            import sounddevice
            sounddevice.play(np.frombuffer(decode(row["ticket"]),"<i2"),RATE,blocking=True)
        return dict(lang=lang,samples=row["metrics"]["samples"],playback=args.play,
                    private_wav=str(path_for(row["ticket"])))
    finally:
        engine.close()
