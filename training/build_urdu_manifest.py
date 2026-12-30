"""Build a private, speaker-disjoint Urdu ASR manifest from Common Voice TSV files.

Raw audio and generated manifests belong under private/ and are intentionally not
checked into Git.  The source split is preserved: train speakers never appear in
the held-out dev split.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path

csv.field_size_limit(2**31 - 1)

LATIN = re.compile(r"[A-Za-z]")
NUMBER = re.compile(r"(?:\d|\b(?:ایک|دو|تین|چار|پانچ|چھ|سات|آٹھ|نو|دس)\b)")
CURRENCY = re.compile(r"(?:روپے?|روپیہ|ڈالر|پاؤنڈ|€|\$|£)")
CORRECTION = re.compile(r"(?:نہیں\s*[،,]?\s*میرا مطلب|مطلب ہے|یعنی)")


def load_rows(root: Path, split: str) -> list[dict[str, str]]:
    with (root / f"{split}.tsv").open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path("private/phase-20/common-voice"))
    ap.add_argument("--output", type=Path, default=Path("private/phase-20/urdu-manifest.jsonl"))
    args = ap.parse_args()
    durations: dict[str, float] = {}
    with (args.root / "clip_durations.tsv").open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            durations[row["clip"]] = float(row["duration[ms]"]) / 1000.0
    args.output.parent.mkdir(parents=True, exist_ok=True)
    counts = {"train": 0, "dev": 0}
    speakers: dict[str, set[str]] = {"train": set(), "dev": set()}
    with args.output.open("w", encoding="utf-8") as out:
        for split in ("train", "dev"):
            for row in load_rows(args.root, split):
                name = Path(row["path"]).name
                audio = args.root / row["path"]
                text = row["sentence"].strip()
                if not audio.exists() or not text:
                    continue
                tags = {
                    "mixed_english": bool(LATIN.search(text)),
                    "number": bool(NUMBER.search(text)),
                    "currency": bool(CURRENCY.search(text)),
                    "correction": bool(CORRECTION.search(text)),
                }
                item = {
                    "audio": str(audio),
                    "text": text,
                    "speaker": row["client_id"],
                    "split": split,
                    "source": "Common Voice Corpus 22 Urdu mirror",
                    "license": "CC0-1.0",
                    "duration_seconds": durations.get(name),
                    "tags": tags,
                }
                out.write(json.dumps(item, ensure_ascii=False) + "\n")
                counts[split] += 1
                speakers[split].add(row["client_id"])
    assert speakers["train"].isdisjoint(speakers["dev"]), "speaker leakage"
    print(json.dumps({"counts": counts, "speakers": {k: len(v) for k, v in speakers.items()}, "speaker_disjoint": True}, ensure_ascii=False))


if __name__ == "__main__":
    main()
