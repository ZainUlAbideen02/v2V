"""Create a consent-first Urdu speech collection plan; never records audio."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

CATEGORIES = ("urdu_only", "urdu_english_mix", "names_places", "numbers_dates_currency",
              "fast_paused", "noise_microphones", "self_correction")


def plan(speakers: int = 24, hours: float = 12.0) -> dict:
    if speakers < 4 or hours <= 0:
        raise ValueError("use at least four speakers and a positive duration")
    return {"schema": 1, "target_hours": hours, "target_speakers": speakers,
            "speaker_split": "speaker-disjoint train/dev/test (70/15/15)",
            "consent_required": True, "recording_local_only": True,
            "categories": [{"name": name, "target_hours": round(hours / len(CATEGORIES), 2)} for name in CATEGORIES],
            "speaker_fields": ["speaker_id", "age_band", "accent_region", "microphone", "consent_id"],
            "exclusions": ["no identifying names in filenames", "no unconsented recordings",
                           "no speaker overlap across splits", "no private traces as labels"],
            "status": "collection_not_started"}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--speakers", type=int, default=24)
    parser.add_argument("--hours", type=float, default=12.0)
    parser.add_argument("--output", type=Path, default=Path("private/phase-25/speech-plan.json"))
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    payload = plan(args.speakers, args.hours)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
