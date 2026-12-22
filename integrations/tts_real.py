"""Explicit wheel integration, no microphone, speakers or network."""
from threading import Event
import socket

import numpy as np

from v2v.synthesis import FIXTURES, fixture
from v2v.voice import Engine, Speech


def test_multilingual_engine_and_interrupt(monkeypatch):
    def offline(*args,**kwargs):
        raise AssertionError("unexpected socket")
    monkeypatch.setattr(socket,"socket",offline)
    engine = Engine()
    try:
        for lang,phrases in FIXTURES.items():
            frames = list(engine.chunks(lang,phrases[0],Event()))
            assert len(frames)>1
            assert any(np.abs(np.frombuffer(p,"<i2").astype(int)).max()>=328 for p,_,_ in frames)
        s = Speech(engine,"case","vi")
        items = fixture("vi","case")
        old = s.push(items[3])
        assert next(old)[1]
        s.reset()
        assert not list(old)
        assert list(s.push(items[0]|dict(utterance="case/2",span="case/2/1")))[0][0]["offset"]==0
        s.close()
    finally:
        engine.close()


def test_empty_and_concurrent_requests():
    from concurrent.futures import ThreadPoolExecutor
    engine = Engine()
    try:
        silent = Speech(engine,"empty","en")
        assert [e["kind"] for e,pcm in silent.flush() if not pcm]==["finish"]
        def speak(lang):
            return sum(len(p) for p,_,_ in engine.chunks(lang,FIXTURES[lang][-1],Event()))
        with ThreadPoolExecutor(4) as executor:
            assert all(size>0 for size in executor.map(speak,FIXTURES))
        # Leave a full producer queue, then close without draining it.
        iterator = engine.chunks("vi",FIXTURES["vi"][-1],Event())
        assert next(iterator)[0]
        engine.close()
        assert not list(iterator)
    finally:
        engine.close()
