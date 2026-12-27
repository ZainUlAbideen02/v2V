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
