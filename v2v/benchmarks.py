"""Seeded CPU/MPS FP32 matmul and offline synthetic audio."""
import argparse
from time import perf_counter_ns

from .diagnostics import inspect
from .metrics import statistics
from .report import problem, save, start

SEED = 1729
ATOL = 1e-4
RTOL = 1e-4


def memory(torch, device):
    samples = {}
    try:
        import psutil
        samples["rss"] = psutil.Process().memory_info().rss
    except Exception as exc:
        samples["rss"] = problem("unavailable", "process memory query failed", exc)
    if device == "mps":
        for name in ("current_allocated_memory", "driver_allocated_memory", "recommended_max_memory"):
            try:
                samples[name] = getattr(torch.mps, name)()
            except Exception as exc:
                samples[name] = problem("unavailable", "MPS counter unavailable", exc)
    return samples


def interval(torch, device, a, b, out):
    if device == "mps":
        torch.mps.synchronize()
    start_ns = perf_counter_ns()
    torch.mm(a, b, out=out)
    if device == "mps":
        torch.mps.synchronize()
    return perf_counter_ns() - start_ns


def trial(torch, device, inputs, reference, warmups, repeats):
    a, b = (x.to(device) for x in inputs)
    out = torch.empty_like(a)
    first = interval(torch, device, a, b, out)
    if reference is None:  # First CPU result, copied before reusing out.
        reference = out.clone()
    for _ in range(warmups):
        interval(torch, device, a, b, out)
    times = [interval(torch, device, a, b, out) for _ in range(repeats)]
    counters = memory(torch, device)
    actual = out.cpu()
    delta = (actual - reference).abs()
    valid = (out.device.type == device and torch.isfinite(actual).all().item()
             and torch.allclose(actual, reference, rtol=RTOL, atol=ATOL))
    case = {"first_ns": first, **statistics(times), "memory_sample_bytes": counters,
            "actual_device": str(out.device), "status": "pass" if valid else "fail"}
    if torch.isfinite(delta).all().item():
        case.update(max_abs=delta.max().item(), mean_abs=delta.mean().item())
    if not valid:
        case["reason"] = "unexpected device, nonfinite output or CPU mismatch"
    return case, reference


def matrices(report, quick):
    warmups, repeats = (1, 3) if quick else (5, 30)
    report["matrix"] = {
        "op": "square torch.mm with out, compute only", "dtype": "fp32",
        "seed": SEED, "atol": ATOL, "rtol": RTOL,
        "inputs": "CPU uniform [-1,1), reset seed per size, identical across devices",
        "reference": "first CPU mm per size vs final result", "warmups": warmups,
        "repetitions": repeats, "first": "per device/shape after square probe and setup",
        "memory": "after timed block, sampled bytes, not peak or dedicated VRAM",
        "cases": [],
    }
    matrix = report["matrix"]
    if report["compute"]["cpu"]["status"] != "pass":
        matrix.update(problem("fail", "CPU reference unavailable"))
        return
    import torch
    matrix["cpu_threads"] = torch.get_num_threads()
    matrix["interop_threads"] = torch.get_num_interop_threads()
    with torch.inference_mode():
        for size in (256, 512, 1024):
            rng = torch.Generator(device="cpu").manual_seed(SEED)
            inputs = [torch.rand((size, size), generator=rng, dtype=torch.float32,
                                 device="cpu") * 2 - 1 for _ in range(2)]
            reference = None
            for device in ("cpu", "mps"):
                case = {"size": size, "device": device}
                matrix["cases"].append(case)
                if report["compute"][device]["status"] != "pass":
                    case.update(problem("skipped", report["compute"][device]["reason"]))
                    continue
                if device == "mps" and reference is None:
                    case.update(problem("skipped", "no valid CPU reference"))
                    continue
                try:
                    result, ref = trial(torch, device, inputs, reference, warmups, repeats)
                    case.update(result)
                    if result["status"] == "pass":
                        reference = ref
                    print(device, size, result["status"], "p50/p95 ms",
                          result["p50_ms"], result["p95_ms"])
                except Exception as exc:
                    case.update(problem("fail", "matmul execution or validation failed", exc))


def run(quick):
    report = start("quick" if quick else "full", "benchmarks")
    report.update(inspect())
    report["workload"] = "smoke test" if quick else "baseline"
    report["timer"] = "perf_counter_ns, linear percentile at (n-1)*q, summaries in ms"
    try:
        matrices(report, quick)
    except Exception as exc:
        report.setdefault("matrix", {}).update(problem("fail", "matrix setup failed", exc))
    report["synthetic"] = {
        "mode": "offline independent 440 Hz mono tones, 20 ms frames + 10 ms tail",
        "timed": "PCM16 to float32 to PCM16, FIFO push and pop, no generation or checks",
        "overflow": "drop oldest, separately force 3 pushes into capacity 2",
        "cases": [],
    }
    for rate in (48000, 16000):
        try:
            from .audio import exercise
            case = exercise(rate, 1 if quick else 60)
            print(rate, "Hz p50/p95 ms", case["p50_ms"], case["p95_ms"], "RTF", case["rtf"])
        except Exception as exc:
            case = {"hz": rate, **problem("fail", "synthetic audio check failed", exc)}
        report["synthetic"]["cases"].append(case)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quick", action="store_true", help="smoke test only")
    raise SystemExit(save(run(parser.parse_args().quick)))
