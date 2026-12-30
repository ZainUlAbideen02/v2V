"""Validate benchmark completeness and reviewer independence."""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path


def validate(payload: dict) -> dict:
    records = payload.get("records", [])
    errors: list[str] = []
    seen: set[tuple[str, str, str]] = set()
    for row in records:
        if row.get("source") and row.get("reference"):
            key = (row.get("direction", ""), row["source"], row["reference"])
            if key in seen:
                errors.append(f"duplicate:{row.get('id')}")
            seen.add(key)
        if row.get("reference_status") == "human_reviewed":
            if not row.get("reviewer_1") or not row.get("reviewer_2"):
                errors.append(f"missing_reviewers:{row.get('id')}")
            if row.get("reviewer_1") == row.get("reviewer_2"):
                errors.append(f"non_independent_review:{row.get('id')}")
            if not row.get("adjudication"):
                errors.append(f"missing_adjudication:{row.get('id')}")
    filled = [r for r in records if r.get("source") and r.get("reference")]
    reviewed = [r for r in filled if r.get("reference_status") == "human_reviewed"]
    counts = Counter(r.get("direction") for r in reviewed)
    return {"rows": len(records), "filled": len(filled), "human_reviewed": len(reviewed),
            "reviewed_by_direction": dict(counts), "errors": errors,
            "promotion_ready": not errors and len(reviewed) >= payload.get("target_rows", 1000)
            and all(counts[d] >= payload.get("target_per_direction", {}).get(d, 0) for d in ("en:ur", "ur:en"))}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    print(json.dumps(validate(json.loads(args.manifest.read_text(encoding="utf-8"))), indent=2))


if __name__ == "__main__":
    main()
