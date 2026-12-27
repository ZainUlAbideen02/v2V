"""Optional microphone-only macOS voice worker. No audio files or output device."""
import base64
import json
import os
from pathlib import Path
import select
import subprocess
import tempfile
import time

import numpy as np

from .languages import tag

RATE = 22050


def selections(spec, inventory):
    """A generic target requires an explicit binding. Never drop a subtag."""
    selected = {}
    for pair in spec.split(","):
        target, locale = map(tag, pair.split("="))
        if target in selected or target not in (locale, locale.split("-")[0]):
            raise ValueError("Incompatible or duplicate voice binding")
        matches = [v for v in inventory if v["tag"] == locale]
        if len(matches) != 1:
            raise ValueError("Missing or ambiguous compact voice for " + locale)
        selected[target] = matches[0]
    return selected


def canonical(samples, rate):
    samples = np.asarray(samples, dtype="f")
    if (rate not in (16000, 22050, 24000, 44100, 48000)
            or not 0 < len(samples) <= rate * 45 or not np.isfinite(samples).all()):
        raise ValueError("Invalid native audio")
    if rate != RATE:
        # Fractional-delay low-pass FIR, zero padded at both boundaries.
        offsets = np.arange(-64, 65)
        phases = RATE // int(np.gcd(rate, RATE))
        cutoff = .90 * min(1., RATE / rate)
        bank = np.sinc((offsets - np.arange(phases)[:, None]/phases)*cutoff) * np.blackman(129)
        bank = (bank / bank.sum(axis=1, keepdims=True)).astype("f")
        windows = np.lib.stride_tricks.sliding_window_view(np.pad(samples, 64), 129)
        out = np.empty(round(len(samples)*RATE/rate), "f")
        for start in range(0, len(out), 4096):
            block = out[start:start+4096]
            index, phase = np.divmod(np.arange(start, start+len(block))*rate, RATE)
            np.einsum("ij,ij->i", windows[index], bank[phase*phases//RATE], out=block)
        samples = out
    rms = float(np.sqrt(np.mean(samples**2)))
    if not np.isfinite(rms) or rms < .001:
        raise ValueError("Silent native audio")
    gain = min(2., .065/rms, .94/float(np.max(np.abs(samples))))
    return np.rint(samples * (32768*gain)).astype("<i2").tobytes()


class Native:
    """Single caller under the microphone server's live semaphore."""
    def __init__(self, spec=None):
        self.directory = tempfile.TemporaryDirectory()
        self.binary = Path(self.directory.name)/"speech"
        self.process = None
        try:
            subprocess.run(["/usr/bin/swiftc", Path(__file__).with_name("speech.swift"),
                            "-o", self.binary], check=True, timeout=60)
            self.inventory = self.start()
            self.selected = {} if spec is None else selections(spec, self.inventory)
            self.labels = {k: f"macOS · {v['name']} ({v['tag']})" for k, v in self.selected.items()}
        except BaseException:
            self.close()
            raise

    def start(self):
        self.process = subprocess.Popen([self.binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL, bufsize=0)
        os.set_blocking(self.process.stdin.fileno(), False)
        return self.receive(lambda: False)

    def receive(self, cancelled):
        deadline = time.monotonic() + 8
        pipe = self.process.stdout
        data = bytearray()
        while len(data) < 12_000_000:
            if cancelled() or time.monotonic() >= deadline:
                raise TimeoutError("Native speech interrupted")
            if select.select([pipe], [], [], .05)[0]:
                part = os.read(pipe.fileno(), 65536)
                if not part:
                    break
                data.extend(part)
                if data.endswith(b"\n"):
                    return json.loads(data)
        raise RuntimeError("Incomplete native response")

    def render(self, target, text, cancelled=lambda: False):
        voice = self.selected[target]
        if not text.strip() or len(text) > 4096 or any(ord(c) < 32 for c in text):
            raise ValueError("Invalid speech request")
        try:
            if self.process is None and voice not in self.start():
                raise RuntimeError("Voice inventory changed")
            request = json.dumps(dict(id=voice["id"], text=text), ensure_ascii=False).encode()+b"\n"
            if self.process.stdin.write(request) != len(request):
                raise RuntimeError("Incomplete request")
            result = self.receive(cancelled)
            samples = np.frombuffer(base64.b64decode(result["audio"], validate=True), "<f4")
            return canonical(samples, result["rate"])
        except (OSError, RuntimeError, ValueError, KeyError, TypeError) as exc:
            # Never accept partial audio or reuse a worker with a pending callback.
            self.reset()
            raise RuntimeError("Native voice unavailable") from exc

    def reset(self):
        if self.process is not None:
            self.process.kill()
            self.process.wait()
            self.process.stdin.close()
            self.process.stdout.close()
            self.process = None

    def close(self):
        self.reset()
        self.directory.cleanup()


if __name__ == "__main__":
    from contextlib import closing
    with closing(Native()) as worker:
        for item in worker.inventory:
            print(item["tag"], item["name"])
