"""Generated samples and a controlled token decoder. No devices or weights."""
from types import SimpleNamespace

import numpy as np
import pytest

from integrations.recognition_study import align, literal, paired, score
from v2v.languages import Registry
from v2v.microphone import interpret
from v2v.whisper import Whisper


@pytest.mark.parametrize("lead", [0, 320, 3200, 6400])
def test_align_only_touches_exact_leading_silence(lead):
    speech = np.zeros(16000, dtype="f")
    speech[[0, 2000, 6000, -1]] = [1/32768, .9, .9, -1/32768]
    wave = np.pad(speech, (lead, 100))
    adjusted = align(wave)
    assert np.array_equal(adjusted, np.pad(speech, (3200, 100)))
    assert np.array_equal(wave, np.pad(speech, (lead, 100)))
    assert align(adjusted) is adjusted


def test_no_alignment_if_over_budget_or_silent():
    limit = np.ones(240000, dtype="f")
    assert align(limit) is limit
    assert len(align(limit[:-3200])) == 240000
    silent = np.zeros(4000, dtype="f")
    assert align(silent) is silent


def test_scoring_does_not_hide_missing_phrase_or_added_negative():
    clean = score("One!", "one", "en")
    assert clean["word_edits"] == 1 and clean["plain_word_edits"] == 0
    miss = score("One!", "", "en")
    assert miss["blank"] == miss["first"] == miss["last"] == miss["word_edits"] == 1
    delta = paired([clean, score("One!", "not one", "en")])
    assert delta["new_cue_negation"] == delta["worse"] == 1


def test_literal_checks_require_order_and_repetition():
    checks = dict(repetition=[0, 1], correction=[1, 2], decimal=[3])
    ref = "A A B 1.05"
    old = literal(ref, ref, checks)
    new = literal(ref, "B A 1.5", checks)
    delta = paired([old, new])
    assert all(delta["new_miss_"+key] for key in checks)


def phrase(ids, dst="en", checking=False):
    model = Whisper.__new__(Whisper)
    model.codes = {"en"}
    model.vocab = ["x", "y", "z"]
    model.bytes = {"x": 97, "y": 0xc3, "z": 98}
    model.ct = SimpleNamespace(StorageView=SimpleNamespace(from_array=lambda x: x))
    calls = []

    def generate(x, prompts, **options):
        calls.append(options)
        assert len(prompts[0]) == 4
        assert options == {"beam_size": 1, "max_length": 322}
        if ids is None:
            raise ValueError("unsupported input")
        return [SimpleNamespace(sequences_ids=[ids[:options["max_length"]//2]])]

    model.model = native = SimpleNamespace(generate=generate)
    reg = Registry({"en": "en"}, {"en": "en", "es": "es"}, {})
    stack = SimpleNamespace(reg=reg, default="small", models={"small": model})
    if checking:
        import base64
        from v2v.meaning import check
        result = check(stack, dict(id="a"*32, src="en", dst=dst, source="test", target="test",
                                   rate=22050, pcm=base64.b64encode(b"\x00\x10"*22050).decode()))
    else:
        result = interpret(stack, b"\x00\x10"*240000, "en", dst, False)
    assert len(calls) == 1 and model.model is native
    return result


LONG_IDS = np.random.default_rng(0).choice([0, 2], size=161).tolist()


@pytest.mark.parametrize("ids", [LONG_IDS, [0, 1], [-1], [3]])
@pytest.mark.parametrize("dst", ["en", "es"])
def test_forward_withholds_partial_output(ids, dst):
    result = phrase(ids, dst)
    assert "error" in result and "source" not in result and "target" not in result


@pytest.mark.parametrize("length", [159, 160])
def test_long_complete_output(length):
    assert len(phrase(LONG_IDS[:length])["source"]) == length


def test_forward_keeps_unrelated_decoder_failures():
    with pytest.raises(ValueError, match="unsupported input"):
        phrase(None)


@pytest.mark.parametrize("ids", [LONG_IDS, [0, 1], [-1], [3]])
def test_voice_incomplete_falls_back(ids):
    result = phrase(ids, checking=True)
    assert result["reason"] and not result["heard"] and result["back"] == "test"


@pytest.mark.parametrize("length", [159, 160])
def test_voice_complete(length):
    result = phrase(LONG_IDS[:length], checking=True)
    assert not result["reason"] and len(result["heard"]) == length
