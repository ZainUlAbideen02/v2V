"""Real local model checks with generated input only, no devices or files."""
import base64
from copy import copy
from threading import Event
from types import SimpleNamespace

import pytest

from integrations.meaning_study import ROUTES, pcm, synth
from v2v.meaning import check
from v2v.microphone import interpret, languages
from v2v.profiles import Profiles, translate


@pytest.fixture(scope="module")
def stack():
    models = Profiles("small")
    try:
        yield models
    finally:
        models.close()


def test_forward_real_token_limit(stack):
    # Suppress EOS on generated audio only. Verify the installed decoder's
    # actual ceiling and the single extra token used by the microphone guard.
    model = copy(stack.models["small"])
    native = model.model
    lengths = []

    def generate(*args, **kwargs):
        result = native.generate(*args, **kwargs,
                                 suppress_tokens=[-1, model.vocab.index("<|endoftext|>")])
        lengths.append(len(result[0].sequences_ids[0]))
        return result

    model.model = SimpleNamespace(generate=generate)
    view = copy(stack)
    view.models = {"small": model}
    src, _, script = ROUTES[0]
    audio = synth(stack, src, script)
    model(audio, src)
    result = interpret(view, pcm(audio), src, src, False)
    raw = b"".join(p for p, _, _ in stack.voice.chunks(src, script, Event()))
    answer = check(view, dict(id="a"*32, source=script, target=script, src=src, dst=src,
                              rate=22050, pcm=base64.b64encode(raw).decode()))
    assert lengths == [160, 161, 161]
    assert answer["reason"] and not answer["heard"] and answer["back"] == script
    assert "error" in result and "source" not in result and "target" not in result


def test_mismatched_generated_voice(stack):
    raw = b"".join(p for p,_,_ in stack.voice.chunks("en","The weather is beautiful this morning.",Event()))
    item = dict(id="a"*32, source="Le train arrive.", target="The train arrives.",
                src="fr", dst="en", rate=stack.voice.rate, pcm=base64.b64encode(raw).decode())
    answer = check(stack, item)
    assert bool("weather" in answer["heard"].casefold() and answer["back"])
    direct = translate(stack.mt, answer["heard"], "en", "fr", retry=True)
    assert bool(answer["back"] == direct["text"])
    assert bool(answer["back"] != translate(stack.mt, item["target"], "en", "fr", retry=True)["text"])


@pytest.mark.parametrize("src,dst,script", [
    ("es","fr","La estación está cerca del parque."),
    ("fr","es","Le train part demain à huit heures."),
    ("en","es","The meeting starts tomorrow at five."),
])
def test_real_routes(stack, src, dst, script):
    result = interpret(stack, pcm(synth(stack, src, script)), src, dst, True)
    assert bool(result.get("pcm"))
    answer = check(stack, result)
    assert bool(answer["heard"] and answer["back"] and not answer["reason"])


def test_exact_mappings_and_same_language(stack):
    routes = languages(stack)["routes"]
    assert stack.reg.codes["asr"]["jv"] == "jw" and stack.reg.codes["mt"]["jv"] == "jv"
    assert "nso" in routes["en"] and stack.reg.codes["mt"]["nso"] == "ns"
    assert "ns" not in routes["en"]
    assert bool(translate(stack.mt, "Today is Monday.", "en", "nso", retry=True)["text"])
    assert routes["eu"] == ["eu"]
    item = interpret(stack, pcm(synth(stack, "eu", "Egun on, zer moduz zaude?")), "eu","eu",True)
    assert bool(item.get("pcm") and item["source"] == item["target"])
    assert bool(check(stack, item)["back"])


def test_voice_and_written_diagnostic(stack):
    # Keep the exact generated buffer. The written comparison is diagnostic
    # only and never passed to the target recognizer or used to repair its result.
    script = "Please bring two bottles of water."
    item = interpret(stack, pcm(synth(stack, "en", script)), "en","fr",True)
    saved = item["pcm"]
    voice = check(stack,item)
    assert bool(voice["heard"] and voice["back"])
    written = translate(stack.mt,item["target"],"fr","en",retry=True)["text"]
    assert bool(written and saved == item["pcm"] and check(stack,item) == voice)
    assert bool(voice["back"] == translate(stack.mt,voice["heard"],"fr","en",retry=True)["text"])
    print("Written and audio paths disagree:", voice["back"]!=written,
          "quantity warning:", "numbers" in voice["flags"],
          "negation warning:", "negation" in voice["flags"])
