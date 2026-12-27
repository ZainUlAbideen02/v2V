"""Small controls with no model or device access."""
from types import SimpleNamespace

import numpy as np
import pytest

from integrations.word_review import compare
from v2v.neural import DIGITS, Voices, Worker, compact_ipa, urdu_parts
from v2v.turbo import Turbo, features


def test_urdu_numbers_and_unsupported_content():
    vocab = set(" ".join(DIGITS)+"؟کی")
    assert urdu_parts("كي ۱۲؟", vocab) == ["کی ایک دو ؟"]
    for unsupported in ("کی €", "کی 🪙", "की", "ک"*401, ""):
        with pytest.raises(ValueError):
            urdu_parts(unsupported, vocab)


def test_ipa_compaction():
    assert compact_ipa("t^ʃa^ɪ d^ʒ e^ɪ") == "ʧI ʤ A"


@pytest.mark.parametrize("spec", ["ur=hi-IN/Priya","hi=matcha","en=en-GB/Eleanor",
                                  "es-MX=es-ES/Lucia","zh-Hant=zh-Hans/Speaker",
                                  "es=es-ES/Lucia,es=es-ES/Carmen"])
def test_no_implicit_voice_or_variant(spec):
    with pytest.raises(ValueError):
        Voices(spec)


def test_worker_stops_on_timeout(monkeypatch):
    worker = Worker.__new__(Worker)
    stopped = []
    worker.labels = {"ur":"test"}
    worker.pipe = SimpleNamespace(send=lambda request: None)
    worker.process = object()
    monkeypatch.setattr(worker, "close", lambda: stopped.append(True))
    with pytest.raises(RuntimeError):
        worker.render("ur", "کی", lambda: True)
    assert stopped == [True]


def test_turbo_features_and_decode_boundary():
    bank = features(np.zeros(16000, "f"))
    assert bank.shape == (1,128,3000) and bank.dtype == np.float32 and np.isfinite(bank).all()
    t = Turbo.__new__(Turbo)
    t.eos, t.vocab, t.byte = 1, ["x"], {"x":120}
    assert t.decode([0]*223) == "x"*223
    assert not t.decode([0]*224) and not t.decode([1]) and not t.decode([-1])


def test_private_review_escapes_input_and_preserves_changes():
    source, heard = compare("<b> two cups", "<b> three cups")
    assert "&lt;b&gt;" in source and "<mark>two</mark>" in source
    assert "<mark>three</mark>" in heard and "<b>" not in heard
