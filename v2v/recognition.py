"""Dev-only paired ASR trials, with references confined to scoring."""
import numpy as np

from .asr import Recognition, paced
from .audio import frames
from .live import dev, signal, errors
from .measure import save, millis
from .whisper import Whisper

CONFIG = dict(model="Whisper tiny", device="cpu", threads=4, precision="float32",
              seed=1729, strides=[2,4], frame_ms=20, warmups=1, beam=1, window_s=24,
              onset=.0004, off=.00016, quiet_ratio=1.7, hang_s=.7, overlap_s=.5, pre_s=.3)


def run_clip(backend, x, lang, mode, key, paced_mode=False):
    duration = len(x)/16
    r = Recognition(backend, key, lang, 4 if mode == "stride4" else 2)
    state = dict(drops=0, late_frames=0, high_water=0, backlog_ms=0., pending_frames=0)
    events = []
    if mode in ("whole", "auto"):
        text, detected = backend(x, "auto" if mode == "auto" else lang)
        r.cost = r.elapsed()
        r.count, r.redecoded = 1, len(x)
        e = r.emit("asr_final", len(x), text=text)
        e.update(lang=detected, stable_text=text)
        events.extend([e, r.emit("finish", len(x))])
    else:
        source = (paced(x, 16000, state) if paced_mode else
                  ((frame, i*320) for i, frame in enumerate(frames(x, 16000))))
        for frame, offset in source:
            events.extend(r.push(frame, offset))
        previous_flush = r.elapsed()
        events.extend(r.flush())
    elapsed = r.elapsed()
    r.close()
    finals = {e["span"]: e["text"] for e in events if e["kind"] == "asr_final"}
    output = " ".join(finals.values()).strip()
    partials = [e for e in events if e["kind"] == "asr_partial" and e["text"]]
    stable = [e for e in events if e.get("stable_text")]
    early = [e for e in partials if e["source_end"] < len(x) and
             (not paced_mode or e["ms"] < duration)]
    metrics = dict(**state, elapsed_ms=elapsed, compute_ms=r.cost, rtf=r.cost/duration,
                   duration_ms=duration, calls=r.count, redecoded_ms=r.redecoded/16,
                   partials=len(partials), early=len(early),
                   surviving=sum(finals.get(e["span"], "").startswith(e["text"]) for e in partials),
                   revisions=r.revision, conflicts=sum(e["reason"] == "stable_conflict" for e in events),
                   empty=int(not output), finalization_ms=elapsed-previous_flush if mode not in ("whole","auto") else elapsed,
                   end_lag_ms=max(0, elapsed-duration) if paced_mode else None,
                   first_partial_ms=partials[0]["ms"] if partials else None,
                   first_stable_ms=stable[0]["ms"] if stable else None,
                   partial_source_ms=partials[0]["source_end"]/16 if partials else None)
    if mode == "auto":
        metrics["detected_correct"] = int(events[0]["lang"] == lang)
    return dict(key=key, group=mode+"/"+lang, events=events, output=output, metrics=metrics)


def run(quick=False):
    rows = list(dev("asr"))
    langs = sorted({r["language"] for r in rows})
    if quick:
        rows = [next(r for r in rows if r["language"] == lang) for lang in langs]
    start = millis()
    backend = Whisper()
    load = millis()-start
    try:
        start = millis()
        backend(np.zeros(16000, "f"), langs[0])
        warm = millis()-start
        records = []
        for item in rows:
            audio, lang = signal(item), item["language"]
            if lang not in backend.codes:
                raise ValueError("missing dev language")
            for mode in ("whole", "stride2", "stride4", "auto"):
                result = run_clip(backend, audio, lang, mode, item["id"])
                result["alignment"] = item["alignment"]
                result["source_id"] = item["source_id"]
                result["metrics"].update(errors(item["transcript"], result["output"]))
                records.append(result)
        lang = langs[0]
        samples = [signal(r) for r in rows if r["language"] == lang]
        first = samples[0]
        for label, audio in [("silence", np.zeros(48000, "f")), ("short", first[:11200]),
                             ("noise", np.random.default_rng(1729).normal(0,.001,48000).astype("f")),
                             ("interruption", np.concatenate([first[:40000], np.zeros(16000,"f"),first[:40000]]))]:
            records.append(run_clip(backend, audio, lang, label, label))
        if not quick:
            stitched = np.concatenate(samples)
            record = run_clip(backend, stitched, lang, "paced", "continuous", True)
            record["boundaries"] = np.cumsum([len(s) for s in samples]).tolist()
            records.append(record)
        return save("asr", CONFIG, records, load, warm, quick)
    finally:
        backend.close()


if __name__ == "__main__":
    run()
