"""Explicit real model integration. Independent, reference-free input boundary."""
import pytest
from v2v.cascade import Stack, routes, signal, clips
from v2v.audit_runs import check

@pytest.fixture(scope="module")
def stack():
    stack=Stack()
    yield stack
    stack.close()

def test_real_no_reference(stack,monkeypatch):
    src,dst=routes(stack.reg)[0]
    x=signal(next(c for c in clips() if c["language"]==src))
    def forbidden(*args):
        pytest.fail("unexpected data lookup")
    monkeypatch.setattr("v2v.cascade.dev",forbidden)
    r=stack.run(x,src,[dst],clock=False,stride=2)
    check(r)
    assert any(e["kind"]=="playable" for e in r["events"])
    assert all(not e.get("delivery") for e in r["events"])

def test_safe_mode(stack):
    src,dst=routes(stack.reg)[0]
    x=signal(next(c for c in clips() if c["language"]==src))
    r=stack.run(x,src,[dst],clock=False,mode="safe")
    check(r)
    assert not any(e["kind"] in ("pcm","shadow") for e in r["events"])

def test_outside_pilot(stack):
    assert stack.mt("今日は晴れです。","ja","es")
    assert stack.mt("El río está cerca.","es","de")
