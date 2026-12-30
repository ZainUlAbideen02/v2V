"""Offline contract tests. Fake tokenizer, models and audio only."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from v2v import fidelity, microphone, product
from v2v.languages import Registry
from v2v.madlad import Madlad, directions


@pytest.fixture
def registry():
    reg = Registry({"en": "en", "es": "es"}, {"en": "en", "ur": "ur", "es": "es"}, {})
    reg.edges = {("en", "ur"), ("en", "es"), ("es", "en")}
    return reg


def test_exact_selection(registry):
    selected = directions("en:ur,es:en", registry, {"en","ur","es"})
    assert selected == {("en","ur"),("es","en")}
    registry.installed["mt"] = False
    with pytest.raises(ValueError):
        directions("en:ur", registry, {"en","ur"})


@pytest.mark.parametrize("spec", ["", "en", "en:en", "en:ur,en:ur", "en:ur,", "en:ur-PK",
                                   "en-US:ur", "ur:en", "es:ur", "en:fr", "en:es:ur"])
def test_declines_missing_exact_edge_or_code(registry, spec):
    with pytest.raises(ValueError):
        directions(spec, registry, {"en","es","ur","ur-PK","en-US"})


def test_replay_rejects_model_before_loading(monkeypatch):
    monkeypatch.setattr("sys.argv", ["v2v.product","--replay","--madlad-for","en:ur"])
    monkeypatch.setattr(product, "Profiles", Mock(side_effect=AssertionError))
    with pytest.raises(SystemExit) as exc:
        product.main()
    assert exc.value.code == 2


@pytest.fixture
def model():
    obj = Madlad.__new__(Madlad)
    obj.routes = {("en","es")}
    obj.sp = Mock()
    obj.sp.encode.return_value = [3,4,5]
    obj.sp.unk_id.return_value = 0
    obj.sp.id_to_piece.side_effect = ["<unk>", "<s>", "</s>", "▁", "<2es>", "▁Hello"].__getitem__
    obj.sp.decode.side_effect = lambda pieces: "".join(pieces).replace("▁", " ")
    obj.model = Mock()
    obj.model.translate_batch.return_value = [SimpleNamespace(hypotheses=[["▁Hola"]])]
    return obj


def test_encoder_language_and_eos(model):
    assert model("Hello", "en", "es") == "Hola"
    model.sp.encode.assert_called_once_with("<2es> Hello", out_type=int)
    assert model.model.translate_batch.call_args.args[0] == [["▁","<2es>","▁Hello","</s>"]]


@pytest.mark.parametrize("text", ["", "  ", "x"*4097, "<2en> hello", "x</s>", "<ctrl1>", "<mask>", "＜２ｅｓ＞"])
def test_reserved_tokens_or_length(model,text):
    with pytest.raises(ValueError):
        model(text,"en","es")
    model.model.translate_batch.assert_not_called()


@pytest.mark.parametrize("ids", [[3,4,0],[3,4,4],[3,5],[3,4]+[5]*510])
def test_no_truncation_or_injected_tokens(model, ids):
    model.sp.encode.return_value = ids
    with pytest.raises(ValueError):
        model("Hello","en","es")
    model.model.translate_batch.assert_not_called()


@pytest.mark.parametrize("output", [[],["<unk>"],["<2es>"],["▁"],["abcde"]*16,["x"]*255,["<2","fr>"]])
def test_invalid_output(model,output):
    with pytest.raises(ValueError):
        model.decode(SimpleNamespace(hypotheses=[output]))


@pytest.mark.parametrize("failure", [False,True])
def test_selected_path_never_falls_back(monkeypatch, registry, failure):
    model = Mock(return_value="Hola",routes={("en","es")})
    if failure:
        model.side_effect = RuntimeError
    stack = SimpleNamespace(reg=registry, models={"small":None}, default="small", madlad=model, mt=None)
    monkeypatch.setattr(microphone, "decode", lambda *args: ("Hello","en"))
    baseline = Mock(return_value={"text":"ordinary"})
    monkeypatch.setattr(microphone, "translate", baseline)
    raw = b"\x00\x10"*8000
    result = microphone.interpret(stack,raw,"en","es",False)
    baseline.assert_not_called()
    if failure:
        assert "error" in result and "target" not in result and "pcm" not in result
    else:
        assert result["translator"] == "madlad" and result["target"] == "Hola"
    assert microphone.interpret(stack,raw,"en","ur",False)["translator"] == "m2m100"
    assert microphone.interpret(stack,raw,"en","en",False)["target"] == "Hello"
    model.assert_called_once()
    baseline.assert_called_once()


def test_reverse_check_cannot_replace_model(monkeypatch, registry):
    stack = SimpleNamespace(reg=registry, mt=None)
    monkeypatch.setattr(fidelity, "translate", lambda *a,**kw: {"text":"Buy 7."})
    monkeypatch.setattr(fidelity, "alternatives", Mock(side_effect=AssertionError))
    assert fidelity.check_instruction(stack, "Never buy 7.", "No compres 7.", "en", "es",
                                      lambda:False, allow_alternatives=False) == ("No compres 7.","instruction")
