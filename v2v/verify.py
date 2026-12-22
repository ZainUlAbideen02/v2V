"""Recompute recorded summaries with the standard library, independent of metrics.py."""
import json
import math
import statistics
import sys
from pathlib import Path

from .report import source_digest


def check(condition, message):
    if not condition:
        raise ValueError(message)


def verify(data):
    check(data["status"] == "pass", "failed run")
    check(data["source_sha256"] == source_digest(), "source differs from this checkout")
    check(data["compute"]["cpu"]["status"] == "pass", "missing CPU")
    mps = data["compute"]["mps"]["status"]
    check(mps in ("pass", "unavailable"), "MPS probe failed")
    if data["mode"] == "diagnostics":
        return
    full = data["mode"] == "full"
    matrix = data["matrix"]
    check(matrix["warmups"] >= (5 if full else 1), "warmups")
    expected = {(size, dev) for size in (256, 512, 1024) for dev in ("cpu", "mps")}
    for case in matrix["cases"]:
        expected.remove((case["size"], case["device"]))
        if case["device"] == "mps" and mps == "unavailable":
            check(case["status"] == "skipped", "unavailable MPS case")
            continue
        check(case["actual_device"].split(":")[0] == case["device"], "wrong device")
        check(case["n"] == matrix["repetitions"] >= (30 if full else 3), "repetitions")
        check(case["first_ns"] >= 0, "first call time")
        verify_times(case)
    check(not expected, "missing matrix cases")
    sizes = {48000: 960, 16000: 320}
    for case in data["synthetic"]["cases"]:
        width = sizes.pop(case["hz"])
        check(case["frame_samples"] == width and case["tail_samples"] == width // 2, "frame")
        check(case["n"] == (3001 if full else 51), "audio count")
        check(case["samples"] == (case["n"] - 1) * width + width // 2, "length")
        seconds = case["samples"] / case["hz"]
        check(seconds == case["represented_s"], "duration")
        check(case["drops"] == 0 and case["overflow_check_drops"] == 1, "drop count")
        check(math.isclose(sum(case["timings_ns"]) / (seconds * 1e9), case["rtf"]), "RTF")
        verify_times(case)
    check(not sizes, "missing sample rates")


def verify_times(case):
    raw = case["timings_ns"]
    check(case["status"] == "pass" and len(raw) == case["n"], "case status/count")
    check(all(type(n) is int and n >= 0 for n in raw), "invalid interval")
    p95 = statistics.quantiles(raw, n=100, method="inclusive")[94]
    check(math.isclose(statistics.median(raw) / 1e6, case["p50_ms"]), "median")
    check(math.isclose(p95 / 1e6, case["p95_ms"]), "p95")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("Supply one or more diagnostic or benchmark JSON paths")
    for arg in sys.argv[1:]:
        verify(json.loads(Path(arg).read_text()))
        print("verified", arg)
