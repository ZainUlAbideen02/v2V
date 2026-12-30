"""Build a private, reviewable English↔Urdu evaluation manifest.

This deliberately does not invent references. Existing local examples are marked
as automatic or pending review; only two independent human reviews can make a
row promotion evidence.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Iterable

ROUTES = (("en", "ur"), ("ur", "en"))
SOURCES = (Path("private/sprint/reserved.json"), Path("private/madlad/dialogue.json"))
TAGS = ("conversational", "names_places", "numbers_dates_currency", "negation", "correction", "code_switching")


def tag(text: str, other: str) -> list[str]:
    result = ["conversational"]
    if any(c.isdigit() for c in text + other) or any(c in text + other for c in "$€£%:/"):
        result.append("numbers_dates_currency")
    if any(x in text.casefold() for x in ("no", "not", "don't", "never")) or "نہیں" in text or "نہ" in text:
        result.append("negation")
    if any(x in text.casefold() for x in ("sorry", "mean", "correction")) or "میرا مطلب" in text:
        result.append("correction")
    if any(c.isupper() for c in text[1:]) or any(c.isdigit() for c in text):
        result.append("names_places")
    if any("a" <= c.casefold() <= "z" for c in text) and any("\u0600" <= c <= "\u06ff" for c in text):
        result.append("code_switching")
    return sorted(set(result))


def rows(paths: Iterable[Path] = SOURCES) -> list[dict]:
    result: list[dict] = []
    seen: set[tuple[str, str, str]] = set()
    number = 0
    for path in paths:
        if not path.exists():
            continue
        for item in json.loads(path.read_text(encoding="utf-8")):
            for src, dst in ROUTES:
                source, reference = item.get(src, "").strip(), item.get(dst, "").strip()
                key = (src, source, reference)
                if not source or not reference or key in seen:
                    continue
                seen.add(key)
                number += 1
                result.append({
                    "id": f"local-{number:04d}", "direction": f"{src}:{dst}",
                    "source": source, "reference": reference,
                    "source_file": str(path), "reference_status": "pending",
                    "source_type": "local_diagnostic", "tags": tag(source, reference),
                    "reviewer_1": None, "reviewer_2": None, "adjudication": None,
                })
    return result


def build(output: Path) -> dict:
    records = rows()
    output.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema": 1, "target_rows": 500,
        "target_per_direction": {"en:ur": 250, "ur:en": 250},
        "required_review": "two independent bilingual reviewers plus adjudication for disagreements",
        "records": records,
        "status": "diagnostic_only_until_human_review",
    }
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return payload


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("private/phase-24/en-ur-eval-manifest.json"))
    args = parser.parse_args()
    payload = build(args.output)
    counts = {route: sum(r["direction"] == route for r in payload["records"]) for route in ("en:ur", "ur:en")}
    print(json.dumps({"output": str(args.output), "rows": len(payload["records"]), "by_direction": counts,
                      "human_reviewed": sum(r["reference_status"] == "human_reviewed" for r in payload["records"])}, indent=2))


if __name__ == "__main__":
    main()
