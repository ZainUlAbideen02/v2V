"""In-memory input and routing tests. No devices or model weights."""
from types import SimpleNamespace
from threading import Thread
from http.client import HTTPConnection
from contextlib import closing

import numpy as np
import pytest

from v2v import microphone
from v2v.languages import Registry


@pytest.fixture
def stack(monkeypatch):
    def recognize(wave, code):
        assert wave.dtype == np.float32 and code == "en"
        return ("Positive" if wave[0] > 0 else "Negative"), code
    monkeypatch.setattr(microphone, "translate",
                        lambda mt, text, a, b, retry: {"text": b+" "+text})
    return SimpleNamespace(
        reg=Registry({"en":"en"}, {"en":"en","ur":"ur","es":"es"}, {"ur":"ur"}),
        default="small", models={"small":recognize}, mt=None,
        voice=SimpleNamespace(profiles={"ur":"ur"},rate=22050,
                              chunks=lambda *a: [(b"\0\1",0,0)]))


def test_phrase_depends_on_microphone_and_route(stack):
    first = microphone.interpret(stack, b"\x00\x10"*8000, "en","ur", True)
    second = microphone.interpret(stack, b"\x00\xf0"*8000, "en","es", True)
    assert first["target"] == "ur Positive" and first["pcm"]
    assert second["target"] == "es Negative" and "pcm" not in second
    assert "pcm" not in microphone.interpret(stack, b"\x00\x10"*8000, "en","ur", False)
    assert "error" in microphone.interpret(stack, bytes(16000), "en","ur", True)


@pytest.mark.parametrize("size",[0, 400, 10001, microphone.LIMIT+2])
def test_invalid_pcm(stack, size):
    with pytest.raises(ValueError):
        microphone.interpret(stack,bytes(size),"en","ur",True)


def test_mic_origin_limits_and_no_replay(stack):
    http = microphone.build(stack)
    worker = Thread(target=http.serve_forever)
    worker.start()
    try:
        host = f"127.0.0.1:{http.server_port}"
        for path, origin, expected in [
            ("/phrase","https://example.org",403),
            ("/control","http://"+host,403),
            ("/phrase","http://"+host,200),
        ]:
            with closing(HTTPConnection(host,timeout=3)) as conn:
                conn.request("POST", path, b"\x00\x10"*8000, {
                    "Origin":origin,"Content-Type":"application/octet-stream",
                    "X-Source":"en","X-Target":"ur","X-Speak":"0"})
                resp=conn.getresponse()
                assert resp.status==expected
                assert resp.getheader("Cache-Control")=="no-store"
    finally:
        http.shutdown()
        worker.join()
        http.server_close()


def test_selected_voice_failure_is_explicit_and_baseline_still_works(stack):
    def fail(*args):
        raise RuntimeError

    raw = b"\x00\x10"*8000
    stack.native = SimpleNamespace(labels={"es":"macOS · es-ES"}, render=fail)
    assert "es" in microphone.languages(stack)["voices"]
    result = microphone.interpret(stack, raw, "en", "es", True)
    assert result["warning"] and "pcm" not in result and result["target"]
    assert microphone.interpret(stack, raw, "en", "ur", True)["pcm"]
    assert "warning" not in microphone.interpret(stack, raw, "en", "es", False)


@pytest.mark.parametrize("src,dst,valid", [
    ("en","en",True), ("en","ur",True), ("en","es",False), ("en-GB","en",False),
    ("en","ur-PK",False), ("ur","en",False), ("EN","en",False),
])
def test_same_exact_routes_for_listing_speech_and_check(stack, src, dst, valid):
    stack.reg.edges = {("en","ur")}
    item = dict(id="b"*32, src=src, dst=dst, source="s", target="t", speak=False)
    assert (dst in microphone.languages(stack)["routes"].get(src, [])) == valid
    if valid:
        assert microphone.interpret(stack,b"\x00\x10"*8000,src,dst,False)["target"]
        assert microphone.check(stack,item)["reason"]
    else:
        with pytest.raises(ValueError):
            microphone.interpret(stack,b"\x00\x10"*8000,src,dst,False)
        with pytest.raises(ValueError):
            microphone.check(stack,item)


def test_selected_recognizer_failure_never_falls_back(stack):
    def broken(*args):
        raise RuntimeError("model unavailable")
    stack.turbo_for = {"en"}
    stack.turbo = broken
    with pytest.raises(RuntimeError, match="model unavailable"):
        microphone.interpret(stack,b"\x00\x10"*8000,"en","en",False)
    stack.turbo_for.clear()
    assert microphone.interpret(stack,b"\x00\x10"*8000,"en","en",False)["source"]


def test_forward_turbo_does_not_change_audio_checker(stack):
    import base64
    stack.turbo_for = {"en"}
    stack.turbo = lambda x, code: ("Turbo transcript", code)
    raw = b"\x00\x10"*8000
    item = microphone.interpret(stack,raw,"en","en",False)
    assert item["source"] == "Turbo transcript"
    item.update(pcm=base64.b64encode(raw).decode(),rate=22050)
    assert microphone.check(stack,item)["heard"] == "Positive"


def test_low_confidence_turbo_uses_loaded_small_for_urdu(stack):
    stack.reg = Registry({"en":"en", "ur":"ur"}, {"en":"en", "ur":"ur"}, {"ur":"ur"})
    calls = []

    def turbo(wave, code):
        calls.append("turbo")
        return "", code

    def small(wave, code):
        calls.append("small")
        return "آج موسم بہت اچھا ہے۔", code

    stack.turbo_for = {"ur"}
    stack.turbo = turbo
    stack.models["small"] = small
    item = microphone.interpret(stack, b"\x00\x10" * 8000, "ur", "ur", False)
    assert item["source"] == "آج موسم بہت اچھا ہے۔"
    assert item["recognizer"] == "small-fallback"
    assert calls == ["turbo", "small"]


def test_low_confidence_turbo_keeps_repeat_when_small_is_empty(stack):
    stack.reg = Registry({"en":"en", "ur":"ur"}, {"en":"en", "ur":"ur"}, {"ur":"ur"})
    stack.turbo_for = {"ur"}
    stack.turbo = lambda wave, code: ("", code)
    stack.models["small"] = lambda wave, code: ("", code)
    item = microphone.interpret(stack, b"\x00\x10" * 8000, "ur", "ur", False)
    assert "repeat" in item["error"]


def test_low_confidence_turbo_prefers_opt_in_urdu_checkpoint(stack):
    stack.reg = Registry({"en": "en", "ur": "ur"}, {"en": "en", "ur": "ur"}, {"ur": "ur"})
    calls = []
    stack.turbo_for = {"ur"}
    stack.turbo = lambda wave, code: (calls.append("turbo") or ("", code))
    stack.urdu_model = lambda wave, code: (calls.append("urdu") or ("آج موسم بہت اچھا ہے۔", code))
    stack.models["small"] = lambda wave, code: (calls.append("small") or ("غلط fallback", code))
    item = microphone.interpret(stack, b"\x00\x10" * 8000, "ur", "ur", False)
    assert item["source"] == "آج موسم بہت اچھا ہے۔"
    assert item["recognizer"] == "urdu-finetuned-fallback"
    assert calls == ["turbo", "urdu"]


def test_opt_in_urdu_checkpoint_is_selected_without_changing_other_languages(stack):
    calls = []
    stack.reg = Registry({"en": "en", "ur": "ur"}, {"en": "en", "ur": "ur"}, {"ur": "ur"})
    stack.urdu_model = lambda wave, code: (calls.append(code) or ("آج موسم اچھا ہے۔", code))
    item = microphone.interpret(stack, b"\x00\x10" * 8000, "ur", "ur", False)
    assert item["recognizer"] == "urdu-finetuned"
    assert item["source"] == "آج موسم اچھا ہے۔"
    assert calls == ["ur"]


def test_unresolved_translation_loop_never_reaches_voice(stack, monkeypatch):
    def repeat(*args, **kwargs):
        return {"text": "abcde " * 18, "attempts": [1, 2], "cap": True}

    monkeypatch.setattr(microphone, "translate", repeat)
    stack.voice.chunks = lambda *args: pytest.fail("Loop reached speech")
    item = microphone.interpret(stack, b"\x00\x10"*8000, "en", "ur", True)
    assert item["source"] and "Translation failed" in item["error"]
    assert "pcm" not in item and "target" not in item


@pytest.mark.parametrize("failure", ["", "missing", "loop", "cancel", "lost_name", "added_negation"])
def test_retry_only_complete_clauses_after_sustained_loop(stack, monkeypatch, failure):
    original = "Try Vega. Wait, try Orion."
    stack.models["small"] = lambda x, code: (original, code)
    calls = []

    def translate(mt, text, src, dst, retry):
        assert (src, dst) == ("en", "ur")
        calls.append((text, retry))
        if retry or (failure == "loop" and len(calls) == 3):
            return {"text": "abcde " * 15}
        if failure == "missing" and len(calls) == 3:
            return {"text": ""}
        if failure == "added_negation" and len(calls) == 3:
            return {"text": "نہیں"}
        if failure == "lost_name" and len(calls) == 4:
            return {"text": "other"}
        return {"text": "out " + text}

    monkeypatch.setattr(microphone, "translate", translate)
    item = microphone.interpret(stack, b"\x00\x10"*8000, "en", "ur", False,
                                lambda: failure == "cancel")
    if failure:
        assert item.get("error") and "target" not in item
        if failure == "cancel":
            assert calls == [(original, True)]
    else:
        assert calls == [(original, True), ("Try Vega.", False), ("Wait,", False), ("try Orion.", False)]
        assert item["target"] == "out Try Vega. out Wait, out try Orion."


@pytest.mark.parametrize("source", [
    "One sentence.", "One. Unfinished", "Pay 12.50. Wait, pay 10.",
    "One. Two, three, four, five.", "Wait, wait, wait.", "A. Broken. .",
])
def test_loop_recovery_declines_ambiguous_or_over_budget_input(stack, monkeypatch, source):
    stack.models["small"] = lambda x, code: (source, code)

    def translate(mt, text, src, dst, retry):
        assert text == source and retry
        return {"text": "abcde " * 15}

    monkeypatch.setattr(microphone, "translate", translate)
    item = microphone.interpret(stack, b"\x00\x10"*8000, "en", "ur", False)
    assert item.get("error") and "target" not in item
