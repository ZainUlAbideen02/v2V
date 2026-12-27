"""Opt-in tests for the pinned local ONNX and CT2 trials. No physical devices."""
from contextlib import closing
from pathlib import Path

import numpy as np
import pytest

from integrations.neural_study import SPEC, LANGS
from v2v.live import dev, signal
from v2v.neural import Voices
from v2v.turbo import Turbo


def test_real_neural_voices_and_recovery():
    samples = Path("private/neural/panel.txt").read_text().splitlines()[0].split("|")
    with closing(Voices(SPEC)) as voices:
        assert set(voices.labels) == set(LANGS)
        for lang,text in zip(LANGS,samples):
            pcm = np.frombuffer(voices.render(lang,text), "<i2")
            assert 4410 <= len(pcm) <= 22050*45 and 200 < abs(pcm.astype(float)).max() < 32767
        with pytest.raises(ValueError):
            voices.render("ur", samples[-1]+" 🪙")
        with pytest.raises(RuntimeError):
            voices.render("ur", samples[-1], lambda: True)
        assert voices.routes["ur"].process is None and voices.render("ur", samples[-1])


def test_turbo_real_boundary():
    with closing(Turbo()) as model:
        x = signal(next(r for r in dev("asr") if r["language"]=="ur" and len(signal(r)) <= 240000))
        text, lang = model(x,"ur")
        assert text and lang == "ur"
        ids = model.generate(x, "ur", suppress_tokens=[-1,model.eos])
        assert len(ids) == 224 and not model.decode(ids)
