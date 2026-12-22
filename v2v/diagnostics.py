"""Inspect capabilities without opening an audio stream."""
import json
import os
import subprocess

from .report import problem, save, start


def hardware():
    result = {}
    for field, key in (("chip", "machdep.cpu.brand_string"), ("model", "hw.model"),
                       ("physical_cores", "hw.physicalcpu"), ("logical_cores", "hw.logicalcpu"),
                       ("unified_bytes", "hw.memsize")):
        try:
            value = subprocess.check_output(["sysctl", "-n", key], text=True,
                                            stderr=subprocess.PIPE).strip()
            result[field] = value if field in ("chip", "model") else int(value)
        except (OSError, ValueError, subprocess.CalledProcessError) as exc:
            result[field] = problem("unavailable", "sysctl restricted or unsupported", exc)
    try:
        import psutil
        result["available_bytes"] = psutil.virtual_memory().available
    except Exception as exc:
        result["available_bytes"] = problem("unavailable", "memory query failed", exc)
    return result


def audio_devices():
    try:
        import sounddevice as sd
    except PermissionError as exc:
        return problem("skipped", "audio library permission denied", exc)
    except (ImportError, OSError) as exc:
        return problem("unavailable", "sounddevice or PortAudio unavailable", exc)
    except Exception as exc:
        return problem("fail", "audio initialization failed", exc)
    try:
        devices = sd.query_devices()
        if not devices:
            return problem("unavailable", "no devices visible to this process")
        inputs, outputs = sd.default.device
        return {
            "status": "pass",
            "default_input": int(inputs) if inputs >= 0 else None,
            "default_output": int(outputs) if outputs >= 0 else None,
            "devices": [
                {"index": i, "input_channels": d["max_input_channels"],
                 "output_channels": d["max_output_channels"],
                 "default_hz": d["default_samplerate"]}
                for i, d in enumerate(devices)
            ],
        }
    except Exception as exc:
        if isinstance(exc, PermissionError) or any(
            word in str(exc).lower() for word in ("permission", "not permitted", "denied")
        ):
            return problem("skipped", "audio query permission denied", exc)
        return problem("fail", "audio device query failed", exc)


def operation(torch, device):
    with torch.inference_mode():
        value = torch.tensor([2.0, 3.0], device=device).square()
        if device == "mps":
            torch.mps.synchronize()
        if value.device.type != device or value.cpu().tolist() != [4.0, 9.0]:
            raise ValueError("wrong device or unexpected result")
        return {"status": "pass", "device": str(value.device), "square": [4, 9]}


def compute(torch):
    fallback = os.getenv("PYTORCH_ENABLE_MPS_FALLBACK")
    result = {"built": None, "available": None,
              "fallback": fallback if fallback in (None, "0", "1") else "other"}
    try:
        result["cpu"] = operation(torch, "cpu")
    except Exception as exc:
        result["cpu"] = problem("fail", "CPU square or validation failed", exc)
    try:
        result["built"] = torch.backends.mps.is_built()
        result["available"] = torch.backends.mps.is_available()
        if not result["built"]:
            result["mps"] = problem("unavailable", "PyTorch built without MPS")
        elif not result["available"]:
            result["mps"] = problem("unavailable", "MPS runtime unavailable to this process")
        elif fallback not in (None, "0"):
            result["mps"] = problem("fail", "cannot certify MPS with fallback setting")
        else:
            result["mps"] = operation(torch, "mps")
    except Exception as exc:
        result["mps"] = problem("fail", "MPS probe, execution or validation failed", exc)
    return result


def inspect():
    report = {"hardware": hardware(), "audio": audio_devices()}
    try:
        import torch
        report["compute"] = compute(torch)
    except Exception as exc:
        report["compute"] = {"cpu": problem("fail", "torch import failed", exc),
                             "mps": problem("skipped", "torch unavailable")}
    return report


def main():
    report = start("diagnostics", "diagnostics")
    report.update(inspect())
    print(json.dumps(report, indent=2))
    return save(report)


if __name__ == "__main__":
    raise SystemExit(main())
