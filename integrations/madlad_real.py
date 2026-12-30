"""Explicit local integration checks. Generated media only, muted Chrome."""
import base64
from contextlib import closing

import numpy as np
import pytest

from integrations.capture_study import browser, speech, at_rate
from integrations.meaning_study import ROUTES
from v2v.madlad import Madlad
from v2v.microphone import languages
from v2v.profiles import Profiles


@pytest.fixture(scope="module")
def stack():
    with closing(Profiles("small")) as app, closing(Madlad(app.reg, "en:ur,ur:en,es:fr")) as mt:
        app.madlad = mt
        yield app


def test_verified_tokenizer_and_direct_translation(stack):
    mt = stack.madlad
    assert languages(stack)["madladRoutes"] == [("en","ur"), ("es","fr"), ("ur","en")]
    for index in (1, 6, 2):
        a, b, text = ROUTES[index]
        pieces = mt.encode(text, a, b)
        assert pieces[:2] == ["▁", f"<2{b}>"] and pieces[-1] == "</s>"
        result = mt(text, a, b)
        assert result != text and result.strip()
        if b == "ur":
            assert any("\u0600" <= c <= "\u06ff" for c in result)
    for text in ("<2de> Hello.", "<ctrl1> Hi.", "word " * 650):
        with pytest.raises(ValueError):
            mt(text, "en", "ur")
    with pytest.raises(ValueError):
        mt("Hello.", "en", "es")


def test_muted_browser_uses_selected_route_and_control(stack):
    with browser(stack, scripts=[None]) as run:
        for index, engine in [(1, "madlad"), (0, "m2m100")]:
            src, dst, text = ROUTES[index]
            wave = at_rate(speech(stack.voice, src, text), 48000)
            raw = base64.b64encode(np.pad(wave.astype("<f4"), 48000).tobytes()).decode()
            rows, = run(raw=raw, rate=48000, srcTag=src, dstTag=dst, real=True, label="eSpeak NG")
            row, = rows
            assert row["translator"] == engine and row["target"]
            assert row["ready"] > 0 and row["seconds"] > 0
