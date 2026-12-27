"""Explicit provisioning only. Runtime verification has no network repair path."""
import argparse
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from .assets import check

PINS = json.loads(Path(__file__).with_suffix(".json").read_text())


def assets(key, *, fetch=False):
    spec = PINS[key]
    root = Path("models") / spec["revision"]
    for name, (size, digest) in spec["files"].items():
        file = root / name
        if file.resolve() != Path.cwd() / file:
            raise ValueError("Unsafe asset path")
        if fetch and not file.exists():
            from urllib.request import urlopen
            url = f"https://huggingface.co/{spec['model']}/resolve/{spec['revision']}/{name}"
            file.parent.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile(dir=file.parent, delete=False) as out:
                temp = Path(out.name)
                try:
                    with urlopen(url, timeout=120) as response:
                        while out.tell() <= size:
                            block = response.read(min(2**20, size+1-out.tell()))
                            if not block:
                                break
                            out.write(block)
                    out.flush()
                    check(temp, size, digest)
                    temp.replace(file)
                finally:
                    temp.unlink(missing_ok=True)
        check(file, size, digest)
    return root


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("models", choices=PINS, nargs="+")
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    for model in args.models:
        print(model, assets(model, fetch=args.fetch).name, flush=True)
