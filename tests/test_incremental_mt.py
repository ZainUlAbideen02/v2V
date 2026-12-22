"""All policy fixtures use generated strings, never frozen test references."""
import pytest

from v2v.live import units
from v2v.mt import Policy, chrf, risky
from v2v.regressions import check_cases, metrics, useful
from v2v.translation import schedule, translate, replay


def test_chrf_perfect_and_empty():
    assert chrf([("á bé","á bé"),("اردو","اردو")])==100
    assert chrf([("","abc")])==0
    assert chrf([("one two","onetwo")])==100


def test_safety_and_usefulness():
    cases = check_cases()
    results = metrics(cases,useful())
    assert results==dict(trials=20,early_forbidden=0,completions=20,
                         budget_deferrals=20,continuing_early=1)
    assert all(r["events"][-1]["kind"]=="finish" for r in cases)


@pytest.mark.parametrize("text,lang",[("ask Mina","en"),("یہ نہیں","ur"),("đừng","vi"),
                                     ("25 kg","en"),("２０２６","en"),("ok","zz")])
def test_deferral(text,lang):
    assert risky(text,lang)


def test_no_rewrite_after_commit():
    p = Policy("x","en","vi","agreement")
    p.push("the sky is blue.","trời xanh.",100,16)
    result = p.push("the sky is blue. and","trời xanh. và",200,16)
    assert result[-1]["kind"]=="commit"
    old = p.fixed
    result = p.push("no","không",300,2,True)
    assert p.fixed==old and p.conflicted and result[1]["kind"]=="wait"
    assert p.flush()==[]


def test_incomplete_final_and_reset():
    p = Policy("a","vi","en","wait")
    assert all(e["kind"]!="commit" for e in p.push("hôm","today",3,3,True,False))
    p.reset()
    events = p.push("a a","yes yes",7,3,True)
    assert events[1]["text"]=="yes yes" and events[1]["span"].startswith("a/2/")
    assert p.cancel()==[]


def test_replacement_and_cancellation():
    p = Policy("x","ja","en","agreement")
    p.push("猫","cat",1,0)
    assert p.push("犬","dog",2,1)[0]["kind"]=="revise"
    assert p.erased==3
    p.cancel()
    with pytest.raises(ValueError):
        p.push("猫","cat",3,0)


def test_unicode_schedule_and_no_future():
    text = "a\u0301東京 میں"
    assert list(schedule(text))[-1][0]==text
    calls = []
    def spy(x,*_):
        calls.append(x)
        return "yes"
    def inputs():
        yield "initial",1,1,False
        assert calls==["initial"]
        yield "initial",2,1,False
        yield "different",3,2,True
    r = next(translate(spy,"a","en","vi",inputs(),["agreement"]))
    assert calls==["initial","different"] and r["metrics"]["calls"]==2


def test_asr_trace_join_and_empty():
    item = {"events":[dict(kind="asr_final",text="xin",stable_text="xin",ms=40),
                      dict(kind="asr_partial",text="chào",stable_text="",ms=90),
                      dict(kind="asr_final",text="chào",stable_text="chào",ms=120),
                      dict(kind="finish",ms=123)]}
    assert list(replay(item))[-1]==("xin chào",123,8,True)
    empty = next(translate(None,"a","en","vi",[("",1,0,True)],["replay"]))
    assert empty["metrics"]["empty"]==1 and not empty["metrics"]["commits"]


def test_failed_translation_is_not_spoken():
    def error(*_):
        raise RuntimeError("private failure")
    result = next(translate(error,"a","en","vi",schedule("hello world"),["agreement"]))
    assert result["metrics"]["failures"]>0
    assert not result["metrics"]["commits"]
    assert "private failure" not in str(result)


def test_changed_punctuation_never_silently_rewrites():
    from v2v.boundary import Boundary
    p = Boundary("case","en","vi","agreement")
    p.push("the sky is blue.","bầu trời xanh.",1000,16)
    e = p.push("the sky is blue. birds fly.","bầu trời xanh, chim bay.",2000,26)
    assert e[-1]["kind"]=="commit" and e[-1]["text"]=="bầu trời xanh"
    e = p.push("there is fog","có sương mù",3000,10,True)
    assert p.conflicted and e[-2]["kind"]=="wait"


def test_grapheme_limit_and_inverted_schedule():
    p = Policy("case","en","vi","agreement")
    p.push("a","a",100,1)
    for text, time, stable in [("b",90,1),("x"*4097,200,2),("a",200,2)]:
        with pytest.raises(ValueError):
            p.push(text,"answer",time,stable)


def test_failed_probe_defers_without_exposing_text():
    from v2v.probe_mt import probes, summary
    def fail(*args):
        raise ValueError("private model input")
    trials = list(probes(fail))
    result = summary(dict(run="test", trials=trials, diagnostics={}))
    assert result["failed_updates"] == 24
    assert result["completions"] == result["early"] == 0
    assert "private model input" not in str(trials)
