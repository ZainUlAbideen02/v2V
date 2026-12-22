"""All raw intervals use integer nanoseconds."""
from math import floor, isfinite


def percentile(samples, q):
    if not samples or not 0 <= q <= 1:
        raise ValueError("a sample and a quantile between 0 and 1 are required")
    ordered = sorted(samples)
    position = (len(ordered) - 1) * q
    low = floor(position)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


def statistics(timings):
    return {"timings_ns": timings, "n": len(timings),
            "p50_ms": percentile(timings, 0.5) / 1e6,
            "p95_ms": percentile(timings, 0.95) / 1e6}


def rtf(processing_ns, represented_s):
    if not isfinite(represented_s) or represented_s <= 0:
        raise ValueError("represented seconds must be finite and positive")
    if not isfinite(processing_ns) or processing_ns < 0:
        raise ValueError("time must be finite and nonnegative")
    return processing_ns / 1e9 / represented_s
