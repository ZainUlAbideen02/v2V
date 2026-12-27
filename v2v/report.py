"""Common metadata and immutable, sanitized evidence for local CLI runs."""
import hashlib
import json
import platform
import shutil
import subprocess
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path

REPORTS = Path("reports/phase-1")


def git(*args):
    try:
        return subprocess.check_output(["git", *args], text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def versions():
    result = {}
    for name in ("pip", "torch", "numpy", "psutil", "sounddevice", "pytest"):
        try:
            result[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            result[name] = None
    return result


def source_digest():
    digest = hashlib.sha256()
    paths = list(Path("v2v").glob("*.py")) + list(Path("tests").glob("*.py"))
    paths.extend(Path(".").glob("requirements*.txt"))
    paths.extend(Path("requirements").glob("*.txt"))
    for path in sorted(paths):
        digest.update(path.as_posix().encode() + b"\0" + path.read_bytes() + b"\0")
    return digest.hexdigest()


def start(mode, module):
    now = datetime.now(timezone.utc)
    changes = git("status", "--porcelain")
    return {
        "schema": 1,
        "run_id": now.strftime("%Y%m%dT%H%M%S%fZ-") + mode,
        "utc": now.isoformat(),
        "mode": mode,
        "command": ".venv/bin/python -m v2v." + module + (" --quick" if mode == "quick" else ""),
        "head_at_start": git("rev-parse", "--verify", "HEAD"),
        "dirty_at_start": None if changes is None else bool(changes),
        "source_sha256": source_digest(),
        "python": platform.python_version(),
        "architecture": platform.machine(),
        "macos": platform.mac_ver()[0],
        "dependencies": versions(),
        "disk_free_bytes": shutil.disk_usage(".").free,
    }


def problem(status, reason, exc=None):
    # Raw exception strings can contain local paths and audio device names.
    result = {"status": status, "reason": reason}
    if exc is not None:
        result["error_type"] = type(exc).__name__
    return result


def has_failure(item):
    if isinstance(item, dict):
        return item.get("status") == "fail" or any(map(has_failure, item.values()))
    if isinstance(item, list):
        return any(map(has_failure, item))
    return False


def save(report):
    failed = has_failure(report)
    report["status"] = "fail" if failed else "pass"
    REPORTS.mkdir(parents=True, exist_ok=True)
    path = REPORTS / (report["run_id"] + ".json")
    payload = json.dumps(report, allow_nan=False, separators=(",", ":"))
    with path.open("x", encoding="utf-8") as stream:
        stream.write(payload + "\n")
    print(report["status"], path)
    return int(failed)
