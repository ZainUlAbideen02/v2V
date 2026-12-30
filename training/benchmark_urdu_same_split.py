"""Compare Urdu recognizers on one speaker-disjoint held-out split.

This is an offline benchmark.  It never changes product defaults and writes
only to the private evidence directory unless an explicit output is supplied.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf
from jiwer import cer, wer
from scipy.signal import resample_poly

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def rows_for(manifest: Path, limit: int | None) -> list[dict]:
    rows = [json.loads(line) for line in manifest.open(encoding="utf-8")]
    rows = [row for row in rows if row.get("split") == "dev"]
    return rows if limit is None else rows[:limit]


def audio_for(row: dict) -> np.ndarray:
    audio, rate = sf.read(row["audio"], dtype="float32")
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    if rate != 16000:
        divisor = math.gcd(rate, 16000)
        audio = resample_poly(audio, 16000 // divisor, rate // divisor)
    return np.asarray(audio, dtype="float32")


def run_model(name: str, rows: list[dict]):
    if name == "base-small":
        from v2v.upgrade import Small
        model = Small()
        call = lambda audio: model(audio, "ur")[0]
    elif name == "turbo":
        from v2v.turbo import Turbo
        model = Turbo()
        call = lambda audio: model(audio, "ur")[0]
    elif name == "urdu-finetuned":
        import ctranslate2
        from transformers import WhisperProcessor
        from v2v.whisper import features

        root = Path("private/phase-20/ct2-urdu-small")
        processor = WhisperProcessor.from_pretrained("private/phase-20/whisper-urdu-finetuned")
        tokenizer = processor.tokenizer
        engine = ctranslate2.models.Whisper(str(root), device="mps", compute_type="float16", intra_threads=4, inter_threads=1)
        prompt = [tokenizer.convert_tokens_to_ids(token) for token in
                  ("<|startoftranscript|>", "<|ur|>", "<|transcribe|>", "<|notimestamps|>")]

        def call(audio):
            result = engine.generate(ctranslate2.StorageView.from_array(features(audio)), [prompt], beam_size=1, max_length=448)[0]
            return tokenizer.decode(result.sequences_ids[0], skip_special_tokens=True).strip()
        model = engine
    else:
        raise ValueError(f"unknown recognizer: {name}")

    refs, hyps, latencies = [], [], []
    try:
        for index, row in enumerate(rows, 1):
            started = time.perf_counter()
            hypothesis = call(audio_for(row))
            latencies.append(time.perf_counter() - started)
            refs.append(row["text"])
            hyps.append(hypothesis)
            if index % 50 == 0:
                print(json.dumps({"model": name, "completed": index}), flush=True)
    finally:
        close = getattr(model, "close", None)
        if close:
            close()
        unload = getattr(model, "unload_model", None)
        if unload:
            unload()
    return {
        "model": name,
        "records": len(rows),
        "speaker_count": len({row["speaker"] for row in rows}),
        "wer": wer(refs, hyps),
        "cer": cer(refs, hyps),
        "latency_p50_seconds": float(np.percentile(latencies, 50)),
        "latency_p95_seconds": float(np.percentile(latencies, 95)),
        "empty_outputs": sum(not text for text in hyps),
        "samples": list(zip(refs[:25], hyps[:25])),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, default=Path("private/phase-20/urdu-manifest.jsonl"))
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--models", nargs="+", choices=("base-small", "urdu-finetuned", "turbo"),
                        default=["base-small", "urdu-finetuned", "turbo"])
    parser.add_argument("--output", type=Path, default=Path("private/phase-21/urdu-same-split.json"))
    args = parser.parse_args()
    rows = rows_for(args.manifest, args.limit)
    if not rows:
        raise SystemExit("no held-out Urdu rows found")
    results = [run_model(model, rows) for model in args.models]
    output = {"manifest": str(args.manifest), "split": "dev", "records": len(rows),
              "speakers": len({row["speaker"] for row in rows}), "results": results}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"output": str(args.output), "records": len(rows),
                      "models": [result["model"] for result in results]}))


if __name__ == "__main__":
    main()
