"""Controlled in-memory checks. No microphones, speakers or model weights."""
import base64
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from http.client import HTTPConnection
import json
from threading import Event, Thread
from types import SimpleNamespace

import numpy as np
import pytest

from v2v import meaning, microphone
from v2v.languages import Registry


def encoded(seconds=1):
    return base64.b64encode(b"\x00\x10" * (22050 * seconds)).decode()


@pytest.fixture
def phrase():
    return dict(id="a"*32, src="en", dst="es", source="The train leaves at five.",
                target="El tren sale a las cinco.", rate=22050, pcm=encoded())


@pytest.fixture
def stack(monkeypatch):
    def recognize(x, lang):
        assert x.dtype == np.float32 and x.ndim == 1 and lang == "es"
        return "El tren no sale a las ocho.", lang

    def reverse(mt, text, src, dst, retry):
        assert (src,dst) == ("es","en") and retry
        return {"text": "The train does not leave at eight." if "no sale" in text
                else "The train leaves at five."}

    monkeypatch.setattr(meaning, "translate", reverse)
    return SimpleNamespace(reg=Registry({"en":"en","es":"es","eu":"eu"},
                                       {"en":"en","es":"es"}, {"es":"es"}),
                           default="small", models={"small":recognize}, mt=None,
                           voice=SimpleNamespace(profiles={"es":"es"}))


def test_voice_overrides_written_even_if_wrong_initial_transcript(stack, phrase):
    result = meaning.check(stack, phrase)
    assert result["id"] == phrase["id"] and result["heard"].startswith("El tren no")
    assert "eight" in result["back"] and result["flags"] == ["negation","numbers"]
    # Simulate a wrong first recognition propagated faithfully in both directions.
    stack.models["small"] = lambda x, code: (phrase["target"], code)
    result = meaning.check(stack, phrase)
    assert result["back"] == phrase["source"] and not result["flags"]
    assert "verified" not in result and "confidence" not in result


def test_possible_changes():
    assert meaning.changes("Tomorrow at five.", "Tomorrow at 5 p.m.", "en") == ["times"]
    assert not meaning.changes("I am here.", "I'm here!", "en")
    assert not meaning.changes("Buy 1,000", "Buy 1000", "en")
    assert "times" in meaning.changes("At 5:30", "At 5:45", "en")
    assert not meaning.changes("At five!", "At ۰۵.", "en")
    assert not meaning.changes("Buy 2 kilograms.", "Buy two kg!", "en")
    assert set(meaning.changes("Tell Jane tomorrow, no more than 4 kg.",
                              "Tell Zain today, more than 5 lb.", "en")) == {
                                  "names","dates","numbers","units","negation"}
    assert "negation" in meaning.changes("نہیں جانا", "جانا", "ur")


def test_resampler_duration_passband_and_alias_rejection():
    t = np.arange(22050)/22050
    for freq in (1000, 9800):
        raw = (np.sin(2*np.pi*freq*t)*16000).astype("<i2").tobytes()
        y = meaning.resample(raw, 22050)
        assert len(y)==16000
        rms = np.sqrt(np.mean(y[100:-100]**2))
        if freq == 1000:
            assert .34 < rms < .35 and np.argmax(abs(np.fft.rfft(y))) == freq
        else:
            assert rms < .001


@pytest.mark.parametrize("fields", [
    {"pcm":None,"speak":False}, {"pcm":encoded(26)}, {"rate":16000},
    {"pcm":"invalid"}, {"pcm":"AAAA"}, {"pcm":base64.b64encode(bytes(44100)).decode()},
])
def test_bounded_text_only(stack, phrase, fields):
    stack.models.clear()
    result = meaning.check(stack, {**phrase, **fields})
    assert not result["heard"] and result["reason"] and result["back"] == phrase["source"]


def test_longer_than_microphone_limit_and_no_truncation(stack, phrase):
    lengths = []
    def decode(x, code):
        lengths.append(len(x))
        return "", code
    stack.models["small"] = decode
    answer = meaning.check(stack, dict(phrase, pcm=encoded(17)))
    assert lengths == [17*16000] and answer["reason"] and not answer["heard"]


def test_unsupported_recognition_and_reverse(stack, phrase):
    del stack.reg.codes["asr"]["es"]
    assert "recognizer" in meaning.check(stack, phrase)["reason"]
    stack.reg.edges = {("en","es")}
    result = meaning.check(stack, phrase)
    assert result["manual"] and not result["back"]
    with pytest.raises(ValueError):
        meaning.check(stack, dict(phrase, dst="es-MX"))


def test_transcription_only_and_same_language(stack):
    assert microphone.languages(stack)["routes"]["eu"] == ["eu"]
    stack.models["small"] = lambda x, lang: ("Kaixo",lang)
    item = microphone.interpret(stack,b"\x00\x10"*8000,"eu","eu",False)
    assert meaning.check(stack,item)["back"] == item["target"] == "Kaixo"
    assert meaning.check(stack,dict(item,pcm=encoded(),rate=22050))["heard"] == "Kaixo"
    with pytest.raises(ValueError):
        microphone.interpret(stack,b"\x00\x10"*8000,"eu","es",False)


@pytest.fixture
def post(stack):
    http = microphone.build(stack)
    worker = Thread(target=http.serve_forever)
    worker.start()
    host = f"127.0.0.1:{http.server_port}"

    def send(path, body, **headers):
        defaults = {"Origin":"http://"+host, "Content-Type":"application/json"}
        with closing(HTTPConnection(host, timeout=6)) as conn:
            conn.request("POST", path, body, {**defaults, **headers})
            response = conn.getresponse()
            assert response.getheader("Cache-Control") == "no-store"
            return response.status, json.load(response)
    try:
        yield send
    finally:
        http.shutdown()
        worker.join()
        http.server_close()


def test_check_boundary(post, phrase):
    data = json.dumps(phrase)
    for key, value in [("Origin","null"), ("Host","example.org"), ("Content-Type","text/plain")]:
        assert post("/check",data,**{key:value})[0] == 403
    for invalid in ("[]","{}","x",json.dumps(dict(phrase,id="")),json.dumps(dict(phrase,src=[]))):
        assert post("/check",invalid)[0] == 400
    assert post("/check",b"",**{"Content-Length":"3000001"})[0] == 400
    assert post("/check?text",data)[0] == 403


@pytest.mark.parametrize("first", ["/phrase","/check"])
def test_live_priority(post, phrase, stack, first):
    entered, release = Event(), Event()

    def recognize(x, code):
        if (code == "es") == (first == "/check"):
            entered.set()
            assert release.wait(5)
        return "Hello", code

    stack.models["small"] = recognize
    def run(path):
        if path == "/check":
            return post(path, json.dumps(phrase))
        return post(path, b"\x00\x10"*8000, **{"Content-Type":"application/octet-stream",
                    "X-Source":"en","X-Target":"en","X-Speak":"0"})

    with ThreadPoolExecutor(1) as pool:
        running = pool.submit(run,first)
        try:
            assert entered.wait(3)
            assert run("/check")[0] == 429
            if first == "/check":
                assert run("/phrase")[0] == 200
        finally:
            release.set()
        assert running.result()[0] == 200


def test_manual_comparison_keeps_voice_transcript(stack, phrase):
    stack.reg.edges = {("en","es")}
    result = meaning.check(stack, phrase)
    assert result["heard"] and result["manual"] and not result["back"]


def test_failed_reverse_never_disguised_as_audio_success(stack, phrase, monkeypatch):
    monkeypatch.setattr(meaning, "translate", lambda *a, **kw: {"text":""})
    result = meaning.check(stack, phrase)
    assert result["manual"] and not result["back"]


def test_target_alias_reaches_recognizer_without_text(stack, phrase, monkeypatch):
    stack.reg = Registry({"en":"en","jv":"jw"}, {"en":"en","jv":"jv"}, {})
    def decode(audio, language):
        assert language == "jw"
        return "Sugeng enjing", language
    stack.models["small"] = decode
    monkeypatch.setattr(meaning, "translate", lambda mt, text, src, dst, retry: {"text":src})
    assert meaning.check(stack, dict(phrase,dst="jv"))["back"] == "jv"


@pytest.mark.parametrize("lang,left,right,cue", [
    ("en","Bring 0.5 kg.","Bring 0.05 kg.","numbers"),
    ("de","0,05 kg","0,5 kg","numbers"),
    ("ur","۰٫۵ کلو","۰٫۰۵ کلو","numbers"),
    ("en","It costs $15.","It costs 15.","currency"),
    ("en","Fifteen dollars","Fifteen euros","currency"),
    ("en","5 pm","5 am","times"),
    ("en","Jane will arrive tomorrow.","James will arrive tomorrow.","names"),
    ("en","Do not call Jane. Call Tom.","Call Jane. Do not call Tom.","negation"),
    ("de","Kauf keine Milch.","Kauf Milch.","negation"),
    ("de","Ich habe keinen Tee.","Ich habe Tee.","negation"),
    ("vi","Tôi không muốn cà phê.","Tôi muốn cà phê.","negation"),
    ("vi","Đừng gọi tôi.","Gọi tôi.","negation"),
])
def test_changed_meaning(lang,left,right,cue):
    assert cue in meaning.changes(left,right,lang)


@pytest.mark.parametrize("lang,left,right", [
    ("en","Meet me at 5 pm.","Meet me at 5:00 p.m."),
    ("en","Meet me at five pm.","Meet me at 17:00."),
    ("en","At 12:00 a.m.","At 00:00."),
    ("en","It costs $15.00.","It costs fifteen dollars."),
    ("es","Son 1.500,05 €","Son 1500,050 euros"),
    ("fr","1 500,50 €","1500,5 euros"),
    ("en","０.５ kg","0.500 kilograms"),
    ("de","Ich habe keine Milch.","Ich habe keine Milch!"),
    ("vi","Tôi không muốn cà phê.","Tôi không muốn cà phê!"),
    ("en","Call Jane. Call Tom.","Call Jane, call Tom."),
])
def test_equivalent_cues(lang,left,right):
    assert not meaning.changes(left,right,lang)


def test_signs_and_ambiguous_separators():
    assert "numbers" in meaning.changes("−0.5 kg", "0.5 kg", "en")
    assert not meaning.changes("-0.5 kg", "−0.50 kg", "en")
    assert "numbers" in meaning.changes("0.005", "5", "de")
    assert meaning.quantity("1,234","und") == "1,234"
    assert meaning.quantity("1,234","en") == "1234"
    assert meaning.quantity("1,234","de") == "1.234"
