"""Prepare the private English↔Urdu benchmark and reviewer queue.

The queue contains real local examples plus empty, categorised slots. Empty
slots are intentionally not scored: this tool never fabricates translations or
speech labels.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from training.build_en_ur_eval_manifest import rows

DIRECTIONS = ("en:ur", "ur:en")
CATEGORIES = ("conversational", "negation", "names_places", "numbers_dates_currency",
              "correction", "code_switching", "idiom_politeness")


def prepare(target: int = 1000) -> dict:
    if target < 2 or target % 2:
        raise ValueError("target must be an even number")
    records = rows()
    used = {r["id"] for r in records}
    slots = target - len(records)
    per_direction = target // 2
    for i in range(slots):
        direction = DIRECTIONS[i % 2]
        category = CATEGORIES[(i // 2) % len(CATEGORIES)]
        records.append({"id": f"review-slot-{i + 1:04d}", "direction": direction,
                        "source": "", "reference": "", "source_file": None,
                        "reference_status": "unfilled", "source_type": "reviewer_supplied",
                        "tags": [category], "reviewer_1": None, "reviewer_2": None,
                        "adjudication": None})
    return {"schema": 2, "target_rows": target, "target_per_direction": dict.fromkeys(DIRECTIONS, per_direction),
            "required_reviewers": 2, "categories": list(CATEGORIES), "records": records,
            "status": "unfilled_slots_are_not_evidence"}


def write_queue(payload: dict, json_path: Path, csv_path: Path) -> None:
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    fields = ["id", "direction", "category", "source", "reference", "reference_status",
              "reviewer_1", "reviewer_2", "adjudication", "notes"]
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in payload["records"]:
            writer.writerow({"id": row["id"], "direction": row["direction"],
                             "category": row["tags"][0] if row["tags"] else "",
                             **{key: row.get(key) or "" for key in fields[3:]}})


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", type=int, default=1000)
    parser.add_argument("--json", type=Path, default=Path("private/phase-25/en-ur-benchmark.json"))
    parser.add_argument("--csv", type=Path, default=Path("private/phase-25/reviewer-queue.csv"))
    args = parser.parse_args()
    payload = prepare(args.target)
    write_queue(payload, args.json, args.csv)
    print(json.dumps({"rows": len(payload["records"]), "filled": sum(bool(r["source"]) for r in payload["records"]),
                      "unfilled": sum(not bool(r["source"]) for r in payload["records"]),
                      "json": str(args.json), "csv": str(args.csv)}, indent=2))


if __name__ == "__main__":
    main()
