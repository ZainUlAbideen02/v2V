from types import SimpleNamespace
from threading import Event
import numpy as np
import pytest
from v2v.cascade import Stack
from v2v.languages import Registry
from v2v.audit_runs import check
from v2v.measure import millis

def stack():
    s=Stack.__new__(Stack)
    codes={"vi":"vi","en":"en"}
    s.reg=Registry(codes,codes,codes)
    s.asr=lambda x,l:("same same",l)
    s.mt=lambda *a:"response"
    s.voice=SimpleNamespace(chunks=lambda *args:iter([(b"\\x00\\x0f"*2000,millis(),0)]))
    return s

def test_48k_tail():
    r=stack().run(np.ones(48007),"vi",["en"],rate=48000,clock=False)
    check(r)
    assert r["events"][-1]["end"]==48007

@pytest.mark.parametrize("signal",[np.zeros(3200),np.ones(320)*.00001])
def test_empty(signal):
    r=stack().run(signal,"vi",["en"],clock=False)
    assert not r["calls"] and r["events"][-1]["kind"]=="failure"

def test_stop_mid_translation():
    s=stack()
    stop=Event()
    def translate(*args):
        stop.set()
        return "late"
    s.mt=translate
    events=[]
    with pytest.raises(InterruptedError):
        s.run(np.ones(321),"vi",["en"],clock=False,stop=stop,send=events.append)
    assert not any(e.get("text")=="late" for e in events)

def test_failed_request():
    def fail(*args):
        raise TimeoutError
    s=stack()
    s.mt=fail
    r=s.run(np.ones(333),"vi",["en"],clock=False)
    assert r["events"][-1]["error"]=="timeout"

def test_reject_and_check_lineage():
    s=stack()
    with pytest.raises(ValueError):
        s.run(np.empty(0),"vi",["en"])
    with pytest.raises(ValueError):
        s.run(np.ones(20),"vi",["en-US"])
    with pytest.raises(ValueError):
        s.run(np.array([float("nan")]),"vi",["en"],clock=False)
    r=s.run(np.ones(333),"vi",["en"],clock=False)
    r["events"][-1]["samples"]+=1
    with pytest.raises(ValueError):
        check(r)

def test_distinct_caption_only_subscriber():
    r=stack().run(np.ones(400),"vi",["en","vi"],clock=False,caption_targets={"vi"})
    assert [e["dst"] for e in r["events"] if e["kind"]=="drain"]==["en"]
    assert {e["dst"] for e in r["events"] if e["kind"]=="mt"}=={"en","vi"}

def test_failed_synth_preserves_model_final():
    s=stack()
    def fail(*args):
        raise RuntimeError("sensitive")
    s.voice.chunks=fail
    r=s.run(np.ones(400),"vi",["en"],clock=False)
    assert r["events"][-1]["error"]=="render_failed"
    assert any(e["kind"]=="mt" for e in r["events"])
    assert "sensitive" not in str(r)
