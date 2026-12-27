"""Synthetic arrays and simulated native worker failures only."""
from types import SimpleNamespace

import numpy as np
import pytest

from v2v.native import Native, canonical, selections


def test_binding_requires_exact_intent():
    installed = [{"tag": t} for t in ("ar-001", "zh-Hant-TW", "en-GB")]
    assert selections("ar=ar-001,zh-Hant-TW=zh-Hant-TW", installed)["ar"] == installed[0]
    for spec in ("en=en", "en-US=en-GB", "zh-Hans=zh-Hant-TW", "fr=en-GB",
                 "en=en-GB,en=en-GB", "en=en-US"):
        with pytest.raises(ValueError):
            selections(spec, installed)
    with pytest.raises(ValueError):
        selections("ar=ar-001", installed*2)


@pytest.mark.parametrize("rate", [16000, 22050, 24000, 44100, 48000])
def test_conversion_and_headroom(rate):
    t = np.arange(rate) / rate
    x = np.sin(2*np.pi*500*t)
    if rate > 22050:
        x += np.sin(2*np.pi*11500*t)
    y = np.frombuffer(canonical(x, rate), "<i2").astype(float)
    assert len(y) == 22050 and abs(y).max() < .95*32768
    spectrum = abs(np.fft.rfft(y))
    assert spectrum.argmax() == 500 and spectrum[10550] < .01*spectrum[500]


@pytest.mark.parametrize("value", [0, .00001, np.nan, np.inf])
def test_silence_or_invalid(value):
    with pytest.raises(ValueError):
        canonical(np.full(100, value), 22050)


@pytest.mark.parametrize("failure", [TimeoutError, BrokenPipeError, ValueError])
def test_worker_discarded_on_failure(failure):
    worker = Native.__new__(Native)
    worker.selected = {"en":{"id":"test"}}
    calls = []
    worker.process = SimpleNamespace(stdin=SimpleNamespace(write=len, close=lambda: None),
                                     stdout=SimpleNamespace(close=lambda: None),
                                     kill=lambda: calls.append("kill"), wait=lambda: None)

    def fail(cancelled):
        raise failure

    worker.receive = fail
    with pytest.raises(RuntimeError):
        worker.render("en", "Generated.")
    assert worker.process is None and calls == ["kill"]
