"""Explicit artifact provisioning. Local checks never repair or fetch."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

PINS = json.loads(Path(__file__).with_name("artifacts.json").read_bytes())


def folder(stage: str) -> Path:
    return Path("models") / PINS[stage]["revision"]


def check(path: Path, length: int, expected: str) -> None:
    if not path.is_file() or path.is_symlink() or path.stat().st_size != length:
        raise ValueError("missing or incomplete local artifact")
    digest = (hashlib.sha256() if len(expected) == 64 else
              hashlib.sha1(f"blob {length}\0".encode()))
    with path.open("rb") as f:
        while block := f.read(2**20):
            digest.update(block)
    if digest.hexdigest() != expected:
        raise ValueError("artifact hash mismatch")


def provision(stage: str, online: bool = False) -> Path:
    pin = PINS[stage]
    base = folder(stage)
    if base.resolve() != Path.cwd() / base:
        raise ValueError("unexpected model path")
    for name, (size, digest) in pin["files"].items():
        path = base / name
        if online and not path.exists():
            from urllib.request import urlopen
            base.mkdir(exist_ok=True, parents=True)
            url = f"https://huggingface.co/{pin['model']}/resolve/{pin['revision']}/{name}"
            with NamedTemporaryFile(dir=base, delete=False) as tmp:
                scratch = Path(tmp.name)
                try:
                    with urlopen(url, timeout=120) as response:
                        if int(response.headers.get("Content-Length", size)) != size:
                            raise ValueError("unexpected download size")
                        while tmp.tell() < size:
                            chunk = response.read(min(2**20, size - tmp.tell()))
                            if not chunk:
                                break
                            tmp.write(chunk)
                    tmp.flush()
                    check(scratch, size, digest)
                    os.replace(scratch, path)
                finally:
                    scratch.unlink(missing_ok=True)
        check(path, size, digest)
    return base


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["fetch", "check"])
    parser.add_argument("--online", action="store_true")
    args = parser.parse_args()
    if args.online != (args.action == "fetch"):
        parser.error("only fetch --online may use network")
    failed = False
    for stage in PINS:
        try:
            provision(stage, args.online)
            print(json.dumps(dict(stage=stage, status="verified")))
        except Exception as exc:
            failed = True
            print(json.dumps(dict(stage=stage, status="unavailable", error=type(exc).__name__)))
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
