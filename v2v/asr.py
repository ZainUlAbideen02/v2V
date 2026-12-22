"""Bounded prefix recognition, independent frame deadlines and stability events."""
import queue
import threading
import time
from collections import deque

import numpy as np

from .audio import frames
from .live import Session, common, units


class Downsample:
    """Causal 48→16 kHz FIR. 96-sample delay at input rate, no frame resets."""
    def __init__(self):
        t = np.arange(-96, 97)
        h = np.sinc(2 * 7300/48000 * t) * np.blackman(len(t))
        self.h = h / h.sum()
        self.history = np.zeros(192)
        self.count = 0

    def push(self, samples: np.ndarray) -> np.ndarray:
        if not len(samples):
            return np.empty(0, "f")
        x = np.concatenate([self.history, samples])
        self.history = x[-192:].copy()
        out = np.convolve(x, self.h, "valid")[(-self.count) % 3::3]
        self.count += len(samples)
        return out.astype("f")


class Recognition(Session):
    def __init__(self, backend, stream: str, lang: str, stride: float, rate=16000,
                 window=24, pre=0.3, onset=0.0004, off=0.00016, hang=0.7):
        if rate not in (16000, 48000) or not 0 < stride <= window <= 30 or not 0 < off < onset:
            raise ValueError("invalid configuration")
        self.backend, self.stride, self.window = backend, int(stride*16000), int(window*16000)
        self.pre, self.onset, self.off, self.hang = int(pre*16000), onset, off, int(hang*16000)
        super().__init__(stream, lang, f"whisper-{stride}", rate)

    def start(self):
        super().start()
        self.input_end = self.length = self.silence = self.last = self.count = 0
        self.active = False
        self.cost = self.redecoded = 0
        self.ring = deque()
        self.levels = deque(maxlen=15)
        self.filter = Downsample() if self.rate == 48000 else None
        self.overlap = ""
        self.segment = 0
        self.segment_start = 0

    def decode(self, final=False) -> list[dict]:
        start = self.elapsed()
        text, lang = self.backend(np.concatenate(self.ring), self.lang)
        self.cost += self.elapsed()-start
        self.count += 1
        self.redecoded += self.length
        self.last = self.length
        # Only remove a matching multi-grapheme boundary on a physical overlap.
        if self.overlap:
            for n in range(min(len(text), len(self.overlap)), 3, -1):
                if text.startswith(self.overlap[-n:]):
                    text = text[n:].lstrip()
                    break
        if not text.startswith(self.previous):
            self.revision += 1
        conflict = not text.startswith(self.fixed)
        stable = self.fixed
        agreed = common(self.previous, text)
        if not conflict:
            if final:
                stable = text
            elif agreed.startswith(stable):
                stable = agreed
        event = self.emit("asr_final" if final else "asr_partial", self.input_end,
                          text=text, stable=len(units(stable)), source_start=self.segment_start,
                          span=f"{self.generation}-{self.segment}",
                          reason="stable_conflict" if conflict else "agreement")
        event.update(lang=lang, stable_text=stable, decode_start_ms=start)
        self.fixed, self.previous = stable, text
        return [event]

    def push(self, samples: np.ndarray, offset: int) -> list[dict]:
        if (self.done or offset != self.input_end or samples.ndim != 1 or not len(samples)
                or len(samples) > self.rate // 10 or not np.isfinite(samples).all()):
            raise ValueError("invalid or missing frame")
        if len(samples) > self.rate//50:
            raise ValueError("split long capture blocks into frames")
        self.input_end += len(samples)
        frame = self.filter.push(samples) if self.filter else samples
        if not len(frame):
            return []
        self.ring.append(frame.copy())
        self.length += len(frame)
        energy = float(np.mean(frame**2)) ** .5
        self.levels.append(energy)
        if not self.active:
            # Require changing energy at quiet onset to reject steady low-level noise.
            quiet = energy < self.onset*10
            if energy < self.onset or (quiet and energy < 1.7*min(self.levels)):
                self.trim(self.pre)
                return []
            self.active = True
            self.segment_start = max(0, self.input_end-self.length*self.rate//16000)
        self.silence = self.silence+len(frame) if energy < self.off else 0
        if self.silence >= self.hang or self.length >= self.window:
            events = self.decode(True)
            self.active = self.silence < self.hang
            self.overlap = self.previous[-64:] if self.active else ""
            self.trim(8000 if self.active else 0)
            self.segment_start = self.input_end-self.length*self.rate//16000
            self.segment += 1
            self.fixed = self.previous = ""
            self.silence = self.last = 0
            return events
        if self.length-self.last >= self.stride:
            return self.decode()
        return []

    def audio(self, event: dict, samples: np.ndarray) -> list[dict]:
        """Consume a v1 audio envelope and its separate float32 payload."""
        if (event["kind"] != "audio" or event["version"] != 1 or event["rate"] != self.rate
                or event["stream"] != self.stream or event["source_end"] != self.input_end+len(samples)):
            raise ValueError("incompatible audio event")
        return self.push(samples, event["source_start"])

    def trim(self, limit):
        while self.length > limit:
            self.length -= len(self.ring.popleft())

    def flush(self):
        if self.done:
            return []
        result = self.decode(True) if self.active and self.ring else []
        self.end = self.input_end
        self.trim(0)
        return result + super().flush()

    def cancel(self):
        self.trim(0)
        return super().cancel()


def paced(samples: np.ndarray, rate: int, state: dict, capacity=150):
    """A producer with absolute monotonic deadlines never waits for decoding."""
    q = queue.Queue(capacity)
    stop = threading.Event()
    ended = threading.Event()
    start = time.monotonic()
    def producer():
        offset = 0
        try:
            for frame in frames(samples, rate):
                due = start + (offset + len(frame))/rate
                if stop.wait(max(0, due-time.monotonic())):
                    break
                state["late_frames"] += int(time.monotonic()-due > .005)
                try:
                    q.put_nowait((frame, offset, due))
                except queue.Full:
                    state["drops"] += 1
                state["high_water"] = max(state["high_water"], q.qsize())
                offset += len(frame)
        finally:
            ended.set()
    thread = threading.Thread(target=producer, daemon=True)
    thread.start()
    try:
        while not ended.is_set() or not q.empty():
            try:
                frame, offset, due = q.get(timeout=.05)
            except queue.Empty:
                continue
            state["backlog_ms"] = max(state["backlog_ms"], 1000*(time.monotonic()-due))
            yield frame, offset
    finally:
        stop.set()
        thread.join()
        state["pending_frames"] = q.qsize()


def capture(seconds: int, rate=48000):
    """Only called by an explicit microphone request. No persistence."""
    import sounddevice as sd
    q = queue.Queue(100)
    lost = threading.Event()
    def callback(data, count, timing, status):
        try:
            q.put_nowait(data[:, 0].copy())
        except queue.Full:
            lost.set()
        if status:
            lost.set()
    with sd.InputStream(channels=1, samplerate=rate, blocksize=rate//50,
                        dtype="float32", callback=callback):
        for i in range(seconds*50):
            if lost.is_set():
                raise BufferError("capture loss")
            yield q.get(timeout=2), i*(rate//50)
