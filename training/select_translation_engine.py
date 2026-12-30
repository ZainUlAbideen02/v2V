"""Apply a conservative promotion gate to model-bakeoff JSON results."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def select(results: dict[str, dict], reviewed_rows: int, minimum_rows: int = 1000) -> dict:
    if reviewed_rows < minimum_rows:
        return {"selected": None, "promoted": False, "reason": f"need {minimum_rows} reviewed rows; have {reviewed_rows}"}
    candidates = []
    for name, result in results.items():
        directions = result.get("by_direction", {})
        if not all(d in directions for d in ("en:ur", "ur:en")):
            continue
        quality = sum(directions[d].get("chrf2", 0) for d in ("en:ur", "ur:en"))
        flags = sum(directions[d].get("meaning_flags", 0) + directions[d].get("conflicts", 0)
                    for d in ("en:ur", "ur:en"))
        candidates.append((flags, -quality, name))
    if not candidates:
        return {"selected": None, "promoted": False, "reason": "no complete two-way candidate results"}
    candidates.sort()
    flags, _, name = candidates[0]
    if flags:
        return {"selected": None, "promoted": False, "reason": "best candidate has critical meaning/conflict flags",
                "best_candidate": name, "flags": flags}
    return {"selected": name, "promoted": True, "reason": "two-way reviewed gate passed"}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("results", nargs="+", type=Path, help="JSON result files, one with an engine field or stem")
    parser.add_argument("--reviewed-rows", type=int, required=True)
    args = parser.parse_args()
    results = {path.stem: json.loads(path.read_text(encoding="utf-8")) for path in args.results}
    print(json.dumps(select(results, args.reviewed_rows), indent=2))


if __name__ == "__main__":
    main()
