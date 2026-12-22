"""Stage-neutral event envelope. Offsets refer to the source clock."""
from dataclasses import asdict, dataclass
import json
from pathlib import Path
from time import monotonic_ns
from typing import Iterator

import numpy as np
import regex

from .acquire import sha
from .corpus import normalized, validate

MANIFEST = "7627111f0c530a9588c530fa6c111264538a5efacfd47e2edc0ff2fe229cc276"
DATA = Path("data/phase-2/v1") / MANIFEST


def inside(root: Path, relative: str) -> Path:
    path = root / relative
    if (not relative or Path(relative).is_absolute() or ".." in Path(relative).parts
            or path.resolve() != Path.cwd() / path):
        raise ValueError("unsafe local path")
    return path


def dev(task: str) -> Iterator[dict]:
    data = inside(DATA, "manifest.jsonl").read_bytes()
    if sha(data) != MANIFEST:
        raise ValueError("manifest changed")
    for line in data.splitlines():
        item = json.loads(line)
        if item["split"] == item["original_split"] == "dev" and item["task"] == task:
            validate(item, DATA)
            yield item


def signal(item: dict) -> np.ndarray:
    if item["split"] != "dev" or item["original_split"] != "dev":
        raise ValueError("dev only")
    validate(item, DATA)
    a = item["audio"]
    blob = inside(DATA, a["path"]).read_bytes()
    # In this pinned source the final chunk is mono IEEE float audio.
    x = np.frombuffer(blob[-4*a["frames"]:], dtype="<f4")
    if a["format"] != "float32" or sha(x.tobytes()) != a["decoded_sha256"]:
        raise ValueError("unsupported layout")
    return x


def units(text: str) -> list[str]:
    return regex.findall(r"\X", text)


def common(a: str, b: str) -> str:
    result = []
    for left, right in zip(units(a), units(b)):
        if left != right:
            break
        result.append(left)
    return "".join(result)


def edits(a, b) -> int:
    previous = list(range(len(b)+1))
    for i, left in enumerate(a, 1):
        line = [i]
        for j, right in enumerate(b, 1):
            line.append(min(previous[j]+1, line[-1]+1, previous[j-1]+(left != right)))
        previous = line
    return previous[-1]


def errors(reference: str, output: str) -> dict:
    a, b = normalized(reference), normalized(output)
    return {"word_edits": edits(a.split(), b.split()), "words": len(a.split()),
            "char_edits": edits(list(a), list(b)), "chars": len(a)}


@dataclass(frozen=True)
class Event:
    stream: str
    utterance: str
    seq: int
    kind: str
    source_end: int
    rate: int
    lang: str
    config: str
    ms: float
    text: str = ""
    stable: int = 0
    revision: int = 0
    span: str = ""
    reason: str = ""
    source_start: int = 0
    version: int = 1


class Session:
    """One ordered producer per utterance. The caller owns event storage."""
    def __init__(self, stream: str, lang: str, config: str, rate: int = 16000):
        if not stream or not lang or rate <= 0:
            raise ValueError("missing clock or identity")
        self.stream, self.lang, self.config, self.rate = stream, lang, config, rate
        self.generation = 0
        self.closed = False
        self.start()

    def start(self):
        if self.closed or (self.generation and not self.done):
            raise ValueError("invalid restart")
        self.generation += 1
        self.origin = monotonic_ns()
        self.seq = self.end = self.revision = 0
        self.done = False
        self.previous = self.fixed = ""

    def elapsed(self):
        return (monotonic_ns() - self.origin) / 1e6

    def emit(self, kind: str, end: int, **values) -> dict:
        if self.done or end < self.end or end < 0:
            raise ValueError("closed or unordered stream")
        self.end = end
        self.seq += 1
        self.done = kind in {"finish", "cancel", "failure"}
        uid = f"{self.stream}/{self.generation}"
        return asdict(Event(self.stream, uid, self.seq, kind, end, self.rate, self.lang,
                            self.config, self.elapsed(), revision=self.revision, **values))

    def flush(self):
        return [] if self.done else [self.emit("finish", self.end)]

    def cancel(self):
        return [] if self.done else [self.emit("cancel", self.end)]

    def reset(self):
        events = self.cancel()
        self.start()
        return events

    def close(self):
        result = self.cancel()
        self.closed = True
        return result
