"""Opt-in, budgeted downloads. No dataset loader or archive code is executed."""
import hashlib
import json
import os
import tempfile
from pathlib import Path
from urllib import request, error, parse

ROOT = Path("data/phase-2")
MIB = 1024 ** 2
LIMIT = 250 * MIB


def sha(data):
    return hashlib.sha256(data).hexdigest()


def atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(data)
    os.replace(f.name, path)


def encode(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, allow_nan=False,
                      separators=(",", ":")).encode() + b"\n"


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def download(url, size, *, prefix=False, root=ROOT, opener=None):
    """Count payload bytes, including index files. Reserve before any reads."""
    import fcntl
    root.mkdir(parents=True, exist_ok=True)
    ledger = root / "bytes.json"
    with (root / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        used = json.loads(ledger.read_bytes()) if ledger.exists() else 0
        if type(used) is not int or used < 0 or not 0 < size <= LIMIT - used:
            raise ValueError("transfer budget exceeded")
        atomic(ledger, encode(used + size))
        out = bytearray()
        reading = False
        try:
            opener = opener or request.build_opener(NoRedirect)
            for _ in range(6):
                if parse.urlsplit(url).scheme != "https":
                    raise ValueError("HTTPS required")
                headers = {"Accept-Encoding": "identity"}
                if prefix:
                    headers["Range"] = f"bytes=0-{size-1}"
                try:
                    response = opener.open(request.Request(url, headers=headers), timeout=60)
                except error.HTTPError as exc:
                    with exc:
                        if exc.code not in (301, 302, 303, 307, 308):
                            raise
                        url = parse.urljoin(url, exc.headers["Location"])
                    continue
                with response:
                    if prefix and (response.status != 206 or not response.headers.get(
                            "Content-Range", "").startswith(f"bytes 0-{size-1}/")):
                        raise ValueError("range unsupported")
                    length = response.headers.get("Content-Length")
                    if length is not None and int(length) > size:
                        raise ValueError("oversized asset")
                    while len(out) < size:
                        reading = True
                        chunk = response.read(min(65536, size - len(out)))
                        reading = False
                        if not chunk:
                            break
                        out.extend(chunk)
                    if (not out or (prefix and len(out) != size)
                            or (length and len(out) != int(length))
                            or (not length and not prefix and len(out) == size)):
                        raise ValueError("incomplete or ambiguous asset")
                    return bytes(out)
            raise ValueError("redirect limit reached")
        finally:
            # A failed read can consume bytes without returning them.
            if not reading:
                atomic(ledger, encode(used + len(out)))


REV = "70bb2e84b976b7e960aa89f1c648e09c59f894dd"
BASE = f"https://huggingface.co/datasets/google/fleurs/resolve/{REV}/data/"
LOCALES = {"ur_pk": "ur", "vi_vn": "vi", "en_us": "en"}
SPLITS = ("dev", "test")
PREFIX = 20 * MIB


def resources():
    for group in ("index", "audio"):
        for split in SPLITS:
            for code in LOCALES:
                if group == "index":
                    yield f"{code}/{split}.tsv", MIB
                else:
                    yield f"{code}/audio/{split}.tar.gz", PREFIX


def cached(key, root=ROOT, fetch=False, expected=None):
    size = dict(resources())[key]
    path = root / REV / key
    if not expected or not path.resolve().is_relative_to(root.resolve()) or path.is_symlink():
        raise ValueError("unsafe or unpinned asset")
    if path.exists():
        if path.stat().st_size > size:
            raise ValueError("oversized cache")
        data = path.read_bytes()
        if sha(data) != expected:
            raise ValueError("cache integrity failure")
    elif fetch:
        data = download(BASE + key, size, prefix=key.endswith(".gz"), root=root)
        if sha(data) != expected:
            raise ValueError("upstream hash mismatch")
        atomic(path, data)
    else:
        raise ValueError("missing asset")
    return data


def assets(root=ROOT, fetch=False):
    pins = json.loads(Path(__file__).with_name("fleurs-sha256.json").read_bytes())
    if set(pins) != dict(resources()).keys():
        raise ValueError("incomplete inventory")
    for key, _ in resources():
        cached(key, root, fetch, pins[key])
    return pins
