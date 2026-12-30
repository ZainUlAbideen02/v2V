"""Simulated translation failures and safe readback behavior. No audio devices."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from v2v import fidelity, microphone
from v2v.languages import Registry
from v2v.meaning import listen


@pytest.mark.parametrize("src,dst,text,target,reason", [
    ("en","ur","Meet tomorrow at 7.", "سات بجے ملیں۔", "date"),
    ("ur","en","آج آؤ۔", "Come tomorrow.", "date"),
    ("ur","en","کل", "yesterday", ""),
    ("es","fr","Hoy", "Aujourd’hui", ""),
    ("es","fr","No llames.", "Appelez.", "negation"),
    ("en","fr","Don’t pay.", "Payez.", "negation"),
    ("it","en","Non partire.", "Leave.", "negation"),
    ("hi","en","मत जाओ", "Do not go", ""),
    ("en","de","At 10:15", "Um 10:50", "time"),
    ("en","es","Pay 3.75", "Paga 3,75", ""),
    ("de","en","5 Minuten", "minutes", "number"),
    ("de","en","5 Minuten", "five minutes", ""),
    ("en","ur","Pay 34", "۳۵", "number"),
    ("ur","en","۳۴", "34", ""),
    ("en","fr","5, not 8", "8, pas 5", "number"),
    ("ja","fr","東京", "Tokyo", ""),
    ("en","en","tomorrow","tomorrow",""),
])
def test_conflict(src,dst,text,target,reason):
    assert fidelity.conflict(text,target,src,dst) == reason


@pytest.mark.parametrize("output", [
    ["Appelez Alice et Bob.", "Appelez Bob."],
    ["Alice.", "Bob."],
    ["Appelez Alice.", "Ne contactez pas Bob."],
])
def test_loop_rejects_cross_clause_names_fragments_or_polarity(monkeypatch, output):
    fake = Mock(side_effect=[{"text":text} for text in output])
    monkeypatch.setattr(microphone, "translate", fake)
    assert not microphone.recover_clauses(None,"Call Alice. Call Bob.","en","fr",lambda:False)
    fake.reset_mock()
    assert not microphone.recover_clauses(None,"Call Alice. Call Bob.","en","xx",lambda:False)
    fake.assert_not_called()


@pytest.mark.parametrize("native", [False, True])
def test_held_result_keeps_text_and_never_synthesizes(monkeypatch, native):
    stack = SimpleNamespace(reg=Registry({"en":"en"},{"en":"en","fr":"fr"},{"fr":"fr"}),
                            models={"small":None}, default="small", mt=None)
    monkeypatch.setattr(microphone, "decode", lambda *a: ("Come tomorrow.", "en"))
    monkeypatch.setattr(microphone, "translate", lambda *a,**k: {"text":"Venez."})
    stack.voice = SimpleNamespace(profiles={"fr":"fr"},chunks=Mock())
    if native:
        stack.native = SimpleNamespace(labels={"fr":"voice"},render=Mock())
    item = microphone.interpret(stack,b"\x00\x10"*8000,"en","fr",True)
    assert item["target"] == "Venez." and item["withheld"] == "date"
    assert "pcm" not in item and "Audio withheld" in item["warning"]
    assert "withheld" in listen(stack,item,"fr")[1]
    stack.voice.chunks.assert_not_called()
    if native:
        stack.native.render.assert_not_called()


@pytest.mark.parametrize("case", ["match","unresolved","cancel","reverse_missing","error"])
def test_only_checked_alternative_can_replace_output(monkeypatch, case):
    stack = SimpleNamespace(mt=None, reg=SimpleNamespace(leg=lambda a,b: case!="reverse_missing"))
    back = Mock(side_effect=[{"text":"Don't send 9."},{"text":"Don't buy nine."}])
    monkeypatch.setattr(fidelity,"translate",back)
    other = Mock(return_value=["Achetez 9.", "Ne payez pas 2."])
    if case == "match":
        other.return_value.append("N’achetez pas 9.")
    if case == "error":
        other.side_effect = RuntimeError
    monkeypatch.setattr(fidelity,"alternatives",other)
    result = fidelity.check_instruction(stack,"Don't buy 9.","Ne livrez pas 9.","en","fr",lambda:case=="cancel")
    if case == "match":
        assert result == ("N’achetez pas 9.", "")
    else:
        assert result == ("Ne livrez pas 9.", "" if case=="reverse_missing" else "instruction")
    if case in ("cancel","reverse_missing"):
        back.assert_not_called()
        other.assert_not_called()


@pytest.mark.parametrize("scores,expected", [
    ([], ""), ([float("nan")], ""), ([-0.95], ""), ([-0.35], "decoded"),
])
def test_turbo_uncertain_decode_requests_repeat(scores, expected):
    from v2v.turbo import Turbo
    model = Turbo.__new__(Turbo)
    model._result = Mock(return_value=SimpleNamespace(scores=scores, sequences_ids=[[1]]))
    model.decode = Mock(return_value="decoded")
    assert model(None, "ur") == (expected, "ur")
    model._result.assert_called_once_with(None,"ur",return_scores=True)
    if not expected:
        model.decode.assert_not_called()


def test_direct_candidates_require_valid_prefix_length_and_no_embedded_tags():
    mt = SimpleNamespace(
        routes=Registry({"en":"en"}, {"en":"en","fr":"fr"}, {}),
        sp=SimpleNamespace(encode=lambda text, out_type: text.split(), decode=" ".join),
        model=Mock())
    mt.model.translate_batch.return_value = [SimpleNamespace(hypotheses=[
        ["__en__", "wrong"], ["__fr__", "__es__"], ["__fr__"] + ["x"] * 94,
        ["__fr__", "valid"]])]
    assert list(fidelity.alternatives(mt, "original", "en", "fr")) == ["valid"]
    mt.model.translate_batch.assert_called_once()
    mt.model.reset_mock()
    for text in ("__fr__ test", "long " * 95):
        assert not list(fidelity.alternatives(mt, text, "en", "fr"))
    mt.model.translate_batch.assert_not_called()


def test_no_reverse_inference_for_plain_statement(monkeypatch):
    stack = SimpleNamespace(mt=None, reg=Registry({"en":"en"}, {"en":"en","es":"es"}, {}))
    fake = Mock(side_effect=AssertionError("unnecessary check"))
    monkeypatch.setattr(fidelity, "translate", fake)
    result = fidelity.check_instruction(stack, "I have 5.", "Tengo 5.", "en", "es", lambda:False)
    assert result == ("Tengo 5.", "")
