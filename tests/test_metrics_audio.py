import math

import numpy as np
import pytest

from v2v.audio import Buffer, exercise, frame_size, frames, to_float, to_pcm
from v2v.metrics import percentile, rtf, statistics


def test_linear_percentiles_and_units():
    assert percentile([9], .95) == 9
    assert percentile([10, 2, 6], .5) == 6
    summary = statistics([2_000_000, 1_000_000])
    assert summary["p50_ms"] == 1.5
    assert summary["p95_ms"] == pytest.approx(1.95)
    assert summary["n"] == 2
    assert summary["timings_ns"][0] == 2_000_000


@pytest.mark.parametrize("values,q", [([], .5), ([1], -1), ([1], 1.1)])
def test_invalid_percentile(values, q):
    with pytest.raises(ValueError):
        percentile(values, q)


def test_rtf_seconds():
    assert rtf(500_000_000, 2) == .25
    assert rtf(0, 3) == 0


@pytest.mark.parametrize("elapsed,duration", [(1, 0), (1, -1), (1, math.inf), (1, math.nan), (-1, 1)])
def test_invalid_rtf(elapsed, duration):
    with pytest.raises(ValueError):
        rtf(elapsed, duration)


@pytest.mark.parametrize("rate,width", [(48000, 960), (16000, 320)])
def test_frames_and_tail(rate, width):
    assert frame_size(rate) == width
    signal = np.arange(width * 2 + 3, dtype=np.int16)
    parts = list(frames(signal, rate))
    assert list(map(len, parts)) == [width, width, 3]
    assert np.array_equal(np.concatenate(parts), signal)
    assert list(frames([], rate)) == []
    assert len(list(frames(signal[:width], rate))) == 1
    result = exercise(rate, 1)
    assert result["n"] == 51 and result["samples"] == rate + width // 2
    assert result["drops"] == 0 and result["overflow_check_drops"] == 1
    assert result["represented_s"] == 1.01
    assert result["rtf"] == rtf(sum(result["timings_ns"]), 1.01)


def test_pcm_extrema_and_roundtrip():
    pcm = np.arange(-32768, 32768, dtype=np.int16)
    floats = to_float(pcm)
    assert floats.dtype == np.float32
    assert (floats[0], floats[-1]) == (-1, 32767 / 32768)
    assert np.array_equal(to_pcm(floats), pcm)
    clipped = to_pcm(np.array([-2., -1., -.5, 0., .5, 1., 2.], dtype=np.float32))
    assert clipped.dtype == np.int16
    assert clipped.tolist() == [-32768, -32768, -16384, 0, 16384, 32767, 32767]


def test_overflow_drops_oldest():
    with pytest.raises(ValueError):
        Buffer(0)
    buf = Buffer(3)
    for i in range(5):
        buf.push(i)
    assert buf.drops == 2
    assert [buf.pop() for _ in range(3)] == [2, 3, 4]
    with pytest.raises(IndexError):
        buf.pop()


def test_independent_verifier_rejects_modified_p95():
    from v2v.verify import verify_times
    case = {"status": "pass", **statistics([5, 2, 9, 1])}
    verify_times(case)
    case["p95_ms"] *= 2
    with pytest.raises(ValueError, match="p95"):
        verify_times(case)
