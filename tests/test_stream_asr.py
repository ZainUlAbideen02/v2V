from copy import deepcopy
from pathlib import Path
import socket

import numpy as np
import pytest

from v2v.asr import Downsample, Recognition
from v2v.evidence import validate
from v2v.languages import Registry, tag
from v2v.live import Session, common, errors, inside, signal, units
from v2v.recognition import run_clip


def test_artificial_routes_script_and_direction():
    codes = {x:x for x in ["ar","ja","fr-CA","zh-Hant", "de", "vi"]}
    registry = Registry(codes,codes,codes,{("ar","fr-CA"),("fr-CA","ja")})
    assert registry.route("ar","ja","fr-CA")["available"]
    assert not registry.route("ar","ja")["available"]
    assert not registry.route("ja","ar","fr-CA")["available"]
    assert registry.route("zh-hant","zh-Hant")["bypass"]
    assert not registry.route("zh-Hans","zh-Hans")["available"]
    assert not registry.route("fr","fr")["available"]
    assert not registry.route("zz","zz")["available"]
    for target in ["zz_zz","../../foo",""]:
        with pytest.raises(ValueError):
            tag(target)
    with pytest.raises(ValueError):
        registry.route("ar","ja","ar")


def test_unicode_agreement():
    assert common("你好吗","你好啊")=="你好"
    assert units("e\u0301")==["e\u0301"]
    assert errors("سلام سلام","سلام")["word_edits"]==1


def test_filter_irregular_and_aliasing():
    x = np.sin(2*np.pi*11000*np.arange(12000)/48000)
    filtered = Downsample().push(x)
    state = Downsample()
    actual = np.concatenate([state.push(chunk) for chunk in np.split(x,[1,80,212,8001])])
    assert len(actual)==4000 and np.allclose(filtered,actual,atol=1e-6)
    assert abs(actual[100:]).max()<.001


def fake(samples, lang):
    return ("go go" if len(samples)<1000 else "wait", lang)


def test_stability_rewind_and_final_once():
    r = Recognition(fake,"one","en",.02)
    events = [r.push(np.ones(320), i*320)[0] for i in range(4)]
    assert events[1]["stable_text"]=="go go"
    assert events[3]["reason"]=="stable_conflict"
    assert r.flush()[-1]["kind"]=="finish"
    assert r.flush()==[]
    r.close()
    with pytest.raises(ValueError):
        r.reset()


def test_no_future_audio_or_network(monkeypatch):
    monkeypatch.setattr(socket, "create_connection", lambda *a: pytest.fail("network"))
    def observe(suffix):
        calls = []
        def adapter(x, lang):
            calls.append(x.tobytes())
            return fake(x,lang)
        r = Recognition(adapter,"a","ja",.02)
        a = np.r_[np.ones(960),suffix]
        events = [r.push(a[i:i+320],i)[0] for i in range(0,960,320)]
        return calls,[(e["text"],e["stable"],e["source_end"]) for e in events]
    assert observe(np.zeros(600))==observe(np.ones(600))


def test_missing_frame_cancel_and_reset():
    a,b = [Recognition(fake,k,"en",.02) for k in ("one","two")]
    with pytest.raises(ValueError):
        a.push(np.ones(320),320)
    assert a.cancel()[0]["kind"]=="cancel" and not b.done
    a.reset()
    assert a.push(np.ones(320),0)[0]["utterance"]=="one/2"
    assert a.close() and not a.close()


def test_reject_test_and_unsafe_path(tmp_path):
    with pytest.raises(ValueError):
        signal({"split":"test"})
    for path in ("../x","/absolute","path/../x"):
        with pytest.raises(ValueError):
            inside(Path("private"),path)


def test_corruption():
    row = run_clip(fake,np.ones(8000),"en","whole","mock")
    validate([row])
    for change in ("seq","rtf","clock"):
        wrong = deepcopy(row)
        if change=="seq":
            wrong["events"][0]["seq"]=2
        elif change=="clock":
            wrong["events"][0]["ms"]=-1
        else:
            wrong["metrics"]["rtf"]+=1
        with pytest.raises(ValueError):
            validate([wrong])


def test_silence_pause_and_tail():
    r = Recognition(fake,"input","ja",.2,hang=.04)
    for i in range(6):
        r.push(np.ones(320) if i==2 else np.zeros(320), i*320)
    assert not r.active and r.segment==1
    r.push(np.ones(33),1920)
    assert r.flush()[-1]["source_end"]==1953


def test_invalid_shape_and_closed():
    r = Recognition(fake,"u","vi",1)
    with pytest.raises(ValueError):
        r.push(np.array([np.nan]),0)
    s = Session("s","en","mock")
    s.emit("failure",0,reason="backend")
    with pytest.raises(ValueError):
        s.emit("finish",0)


def test_audio_envelope_and_late_frame():
    source = Session("one","ur","capture",48000)
    r = Recognition(fake,"one","ur",1,rate=48000)
    e = source.emit("audio",960, source_start=0)
    assert r.audio(e,np.ones(960))==[]
    with pytest.raises(ValueError):
        r.audio(e,np.ones(960))
    assert r.flush()[-1]["source_end"]==960


def test_quiet_speech_and_steady_noise():
    r = Recognition(fake,"one","vi",.02)
    for i in range(15):
        assert not r.push(np.full(320,.001),i*320)
    assert r.push(np.full(320,.002),15*320)
    assert r.length<=16*320


def test_pressure_and_clean_shutdown():
    import time
    from v2v.asr import paced
    state = dict(drops=0, late_frames=0, high_water=0, backlog_ms=0)
    iterator = paced(np.ones(320*8),16000,state,capacity=1)
    next(iterator)
    time.sleep(.19)
    list(iterator)
    assert state["high_water"]==1 and state["drops"]>0 and state["pending_frames"]==0


def test_sanitized_cli_failure(monkeypatch,capsys):
    from v2v.lab import main
    def bad(*args,**kwargs):
        raise RuntimeError("PRIVATE INPUT")
    monkeypatch.setattr("v2v.recognition.run",bad)
    assert main(["asr","quick"])==1
    output = capsys.readouterr().out
    assert "PRIVATE" not in output and "failure" in output
