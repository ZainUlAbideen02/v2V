"""Offline mono PCM checks. No device streams or resampling."""
from collections import deque
from time import perf_counter_ns

import numpy as np

from .metrics import rtf, statistics


def frame_size(rate):
    if rate <= 0 or rate % 50:
        raise ValueError("20 ms must contain a whole number of samples")
    return rate // 50


def frames(samples, rate):
    width = frame_size(rate)
    for offset in range(0, len(samples), width):
        yield samples[offset:offset + width]  # Preserve a short tail without padding.


def to_float(pcm):
    return pcm.astype(np.float32) / np.float32(32768)


def to_pcm(samples):
    return np.clip(np.rint(samples * 32768), -32768, 32767).astype(np.int16)


class Buffer:
    def __init__(self, capacity):
        if capacity <= 0:
            raise ValueError("capacity must be positive")
        self.queue = deque(maxlen=capacity)
        self.drops = 0

    def push(self, item):
        if len(self.queue) == self.queue.maxlen:
            self.drops += 1  # deque evicts oldest on append
        self.queue.append(item)

    def pop(self):
        return self.queue.popleft()


def exercise(rate, seconds):
    width = frame_size(rate)
    count = rate * seconds + width // 2
    # Independent signals, with a half frame to exercise the final slice.
    signal = to_pcm(0.75 * np.sin(2 * np.pi * 440 * np.arange(count) / rate))
    queue = Buffer(8)
    timings = []
    consumed = 0
    for index, frame in enumerate(frames(signal, rate)):
        start = perf_counter_ns()
        queue.push((index, to_pcm(to_float(frame))))
        seq, output = queue.pop()
        timings.append(perf_counter_ns() - start)
        if seq != index or not np.array_equal(frame, output):
            raise ValueError("order or PCM mismatch")
        consumed += len(output)

    # Separately force overflow. There is no intentional loss in the timed path.
    stress = Buffer(2)
    for i in range(3):
        stress.push(i)
    if stress.drops != 1 or [stress.pop(), stress.pop()] != [1, 2]:
        raise ValueError("overflow policy mismatch")
    if consumed != count or len(output) != width // 2 or queue.drops:
        raise ValueError("frame loss or wrong tail")
    return {
        "status": "pass", "hz": rate, "frame_samples": width, "samples": consumed,
        "tail_samples": len(output), "represented_s": count / rate, "capacity": 8,
        "drops": queue.drops, "overflow_check_drops": stress.drops,
        "rtf": rtf(sum(timings), count / rate), **statistics(timings),
    }
