"""Evaluate local English↔Urdu MT without treating synthetic references as proof."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from time import perf_counter

from v2v.fidelity import conflict
from v2v.meaning import changes
from v2v.mt import chrf
from v2v.profiles import Profiles, translate


def eligible(manifest: dict, include_automatic: bool = False) -> list[dict]:
    allowed = {"human_reviewed"} | ({"pending", "automatic", "local_diagnostic"} if include_automatic else set())
    return [r for r in manifest.get("records", []) if r.get("reference_status") in allowed
            and r.get("source") and r.get("reference")]


def evaluate(records: list[dict], include_automatic: bool = False) -> dict:
    if not records:
        return {"records": 0, "promotion_evidence": False, "reason": "no eligible human-reviewed rows"}
    result = {"records": len(records), "by_direction": {}, "promotion_evidence": False,
              "reference_mode": "diagnostic_including_local_rows" if include_automatic else "human_reviewed_only"}
    stack = Profiles()
    try:
        for direction in ("en:ur", "ur:en"):
            subset = [r for r in records if r["direction"] == direction]
            scores, timings, blank, flagged, held = [], [], 0, 0, 0
            src, dst = direction.split(":")
            for row in subset:
                start = perf_counter()
                try:
                    target = translate(stack.mt, row["source"], src, dst, retry=True)["text"]
                except (ValueError, RuntimeError):
                    target = ""
                timings.append((perf_counter() - start) * 1000)
                scores.append((target, row["reference"]))
                blank += not bool(target.strip())
                flagged += bool(changes(row["reference"], target, dst))
                held += bool(target and conflict(row["source"], target, src, dst))
            if subset:
                timings.sort()
                result["by_direction"][direction] = {
                    "records": len(subset), "chrf2": chrf(scores), "blank": blank,
                    "meaning_flags": flagged, "conflicts": held,
                    "latency_ms_p50": round(timings[len(timings)//2], 2),
                    "latency_ms_max": round(timings[-1], 2),
                }
    finally:
        stack.close()
    if not include_automatic and all(r.get("reference_status") == "human_reviewed" for r in records):
        result["promotion_evidence"] = len(records) >= 500
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path, default=Path("private/phase-24/en-ur-eval-manifest.json"), nargs="?")
    parser.add_argument("--include-automatic", action="store_true", help="diagnostic only; never promotion evidence")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    result = evaluate(eligible(manifest, args.include_automatic), args.include_automatic)
    text = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
    print(text, end="")


if __name__ == "__main__":
    main()
