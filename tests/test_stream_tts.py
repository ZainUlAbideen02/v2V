"""Artificial PCM, synthetic text and a silent clock. No models or devices."""
from dataclasses import asdict
from threading import Event as Stop
import socket

import pytest

from v2v.check_tts import check_row
from v2v.live import Event
from v2v.measure import millis
from v2v.regressions import useful
from v2v.synthesis import fixture, path_for, trial
from v2v.voice import RATE, Sink, Speech


class Fake:
    profiles = {lang:"mock" for lang in ("en","vi","ur","zh-Hant","es-MX")}
    rate = RATE

    def __init__(self):
        self.calls = []

    def chunks(self,lang,text,stop):
        self.calls.append((lang,text))
        for _ in range(3):
            yield b"\x20\x02"*900,millis(),0.


def commit(i=1,lang="en",text="hello"):
    return asdict(Event("s","s/1",i,"commit",i*10,1000,lang,"fake",i*10,
                        text=text,span=f"s/1/{i}"))


@pytest.mark.parametrize("change",[
    dict(kind="revise"),dict(kind="tentative"),dict(text=" "),dict(span=""),
    dict(version=2),dict(ms=float("nan")),dict(stream="other"),dict(lang="ur"),
    dict(rate=0),dict(source_end=-1),dict(seq=0),dict(text="x"*4097)])
def test_reject_unapproved_or_invalid(change):
    model = Fake()
    s = Speech(model,"s","en")
    with pytest.raises(ValueError):
        list(s.push(commit()|change))
    assert not model.calls


def test_grouped_preserves_repeats_and_final_tail():
    model = Fake()
    s = Speech(model,"s","zh-Hant","grouped")
    def item(i):
        return commit(i,s.lang,"東京")
    assert not list(s.push(item(1)))
    packets = list(s.push(item(2)))
    assert packets[0][0]["spans"]==["s/1/1","s/1/2"]
    assert model.calls==[("zh-Hant","東京 東京")]
    with pytest.raises(ValueError):
        list(s.push(item(3)|dict(span="s/1/1")))
    with pytest.raises(ValueError):
        list(s.push(item(1)|dict(span="unseen")))
    assert not list(s.push(item(3)))
    assert list(s.flush())[-1][0]["kind"]=="finish"
    assert not list(s.flush()) and not s.close()
    assert len(model.calls)==2


def test_timer_and_silence(monkeypatch):
    model = Fake()
    s = Speech(model,"s","en","grouped")
    assert list(s.flush())[0][0]["kind"]=="finish" and not model.calls
    s.reset()
    with pytest.raises(ValueError):
        list(s.push(commit()))
    list(s.push(commit()|dict(utterance="s/2",span="s/2/1")))
    assert not list(s.tick())
    monkeypatch.setattr(s,"elapsed",lambda: 300)
    assert len(list(s.tick()))==3
    assert not list(s.tick())


def test_interruption_generation_isolation_and_close():
    engine = Fake()
    a = Speech(engine,"s","en")
    b = Speech(engine,"other","ur")
    old = a.push(commit())
    first,_ = next(old)
    assert a.reset()[0]["kind"]=="cancel"
    assert list(old)==[] and not b.done
    with pytest.raises(ValueError):
        Sink("s/2",False).enqueue(first,1,Stop())
    new = list(a.push(commit()|dict(utterance="s/2",span="s/2/1")))
    assert new[0][0]["offset"]==0 and new[0][0]["utterance"]=="s/2"
    a.close()
    with pytest.raises(ValueError):
        a.reset()
    assert b.close()[0]["kind"]=="cancel"


def test_pressure_drain_late_and_cancel():
    sink = Sink("s/1",False,capacity_ms=200,startup_ms=50)
    def block(i):
        return dict(utterance="s/1",frames=2205,hz=RATE,offset=i*2205)
    stop = Stop()
    for i in range(3):
        sink.enqueue(block(i),0,stop)
    assert sink.wait==100 and sink.high==4410
    sink.enqueue(block(3),500,stop)
    assert sink.underflow==200
    sink.cancel(550)
    assert sink.consumed+sink.discarded==8820 and sink.pending==0
    with pytest.raises(ValueError):
        sink.enqueue(block(4),600,stop)
    second = Sink("s/1",False)
    second.enqueue(block(0),10,stop)
    second.drain(11)
    second.cancel(500)
    assert second.consumed==2205 and second.discarded==0


def test_scripted_handoff_no_network(monkeypatch):
    def forbidden(*args,**kwargs):
        pytest.fail("unexpected socket")
    monkeypatch.setattr(socket,"socket",forbidden)
    s = Speech(Fake(),"continuing","vi")
    spans = [e for e in useful() if e["kind"]=="commit"]
    events = [out for e in spans for out,_ in s.push(e)]
    assert len(spans)==2 and len(events)==6
    assert events[-1]["offset"]+events[-1]["frames"]==5400
    assert len(list(s.flush()))==1


@pytest.mark.parametrize("exc",[TimeoutError,RuntimeError])
def test_failure_does_not_leak(exc):
    class Bad(Fake):
        def chunks(self,*args):
            raise exc("private text")
    s = Speech(Bad(),"s","en")
    out = list(s.push(commit()))
    assert out[0][0]["kind"]=="failure" and "private text" not in str(out)
    assert not list(s.flush())


def test_report_tampering_and_audio_path(monkeypatch):
    import v2v.synthesis as synth
    from v2v.acquire import sha
    audio = []
    def save(pcm):
        audio.append(pcm)
        return "test",sha(pcm)
    monkeypatch.setattr(synth,"store_audio",save)
    monkeypatch.setattr(synth,"decode",lambda t:audio[0])
    row = trial(Fake(),"small","en",fixture("en","s")[:1]+[fixture("en","s")[-1]|dict(ms=1)])
    check_row(row,audio[0])
    with pytest.raises(ValueError):
        check_row(row,audio[0][2:])
    row["events"][1]["offset"]+=1
    with pytest.raises(ValueError):
        check_row(row,audio[0])
    with pytest.raises(ValueError):
        path_for("../outside")


def test_unsupported_profile():
    with pytest.raises(ValueError):
        Speech(Fake(),"s","es")


def test_missing_dictionary_blocks_only_affected_language():
    from v2v.languages import Registry
    r = Registry({}, {}, {"fo":"gmq/fo","nb":"gmq/nb"},
                 unavailable={"fo":"missing local dictionary"})
    assert r.route("fo","fo")["tts"]["reason"]=="missing local dictionary"
    assert r.route("nb","nb")["tts"]["available"]


def test_delayed_input_separates_intended_pause():
    sink = Sink("s/1",False)
    for i,now in enumerate([0,350]):
        item = dict(utterance="s/1",hz=RATE,offset=i*2205,frames=2205)
        sink.enqueue(item,now,Stop(),scheduled=300*i)
    assert sink.intentional==200 and sink.underflow==50


def test_silent_or_wrong_rate_output_rejected():
    from v2v.synthesis import metrics
    with pytest.raises(ValueError):
        metrics({"events":[{},{}]},bytes(1000))
    engine = Fake()
    engine.rate = 16000
    s = Speech(engine,"s","en")
    assert list(s.push(commit()))[0][0]["kind"]=="failure"


def test_no_late_audio_from_abandoned_iterator():
    s = Speech(Fake(),"s","en")
    old = s.push(commit())
    s.reset()
    with pytest.raises(ValueError):
        next(old)
