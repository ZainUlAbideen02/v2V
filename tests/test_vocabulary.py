from types import SimpleNamespace
import pytest

from v2v import vocabulary as v


def test_scoped_prompt_does_not_change_shared_model(monkeypatch):
    calls = []
    class ASR:
        def __init__(self):
            self.bytes = {}
            self.model = SimpleNamespace(generate=lambda x,prompts,**opts: calls.append(prompts))

        def __call__(self, audio, language):
            self.model.generate(audio,[["start"]])
            return "example", language

    monkeypatch.setattr(v,"encode",lambda words,byte_map:words)
    model = ASR()
    v.recognize(model,None,"en","Zain")
    v.recognize(model,None,"en")
    assert calls == [[["<|startofprev|>","Zain","start"]],[["start"]]]


def test_short_and_ambiguous_names_are_not_changed():
    assert not list(v.candidates("Please call Jane.", "Zain"))
    assert not list(v.candidates("Jacob", "Jacom, Jacop"))
    assert not list(v.candidates("Please do not call.", "Lahore"))
    assert v.terms("Lahore، لاہور, Lahore，東京") == ["Lahore","لاہور","東京"]


@pytest.mark.parametrize("phrase", ["a,b,c,d,e,f,g","<|transcribe|>","9","x"*41])
def test_reject_invalid_hints(phrase):
    with pytest.raises(ValueError):
        v.terms(phrase)


@pytest.mark.parametrize("hinted,accept", [
    ("Call Jasper tomorrow.", True),
    ("Don't call Jasper tomorrow.", False),
    ("Call Jasper tomorrow!", False),
    ("Call Jasper at five.", False),
])
def test_require_corroboration_without_other_changes(monkeypatch,hinted,accept):
    plain = "Call Jaspar tomorrow."
    monkeypatch.setattr(v,"recognize",lambda *args:(hinted,"en"))
    text,_ = v.guarded(lambda *args:(plain,"en"),None,"en","Jasper")
    assert text == (hinted if accept else plain)
