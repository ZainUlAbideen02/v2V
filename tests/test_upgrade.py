from types import SimpleNamespace
import pytest
from v2v.quality import Retry,summary

class Fake:
    def __init__(self,*responses):
        self.items=iter(responses)
    def translate_batch(self,*args,**kwargs):
        return [SimpleNamespace(hypotheses=[next(self.items)])]

@pytest.mark.parametrize("bad",[[],["wrong"],["x"]*255])
def test_guard(bad):
    m=Retry(Fake(bad,bad))
    with pytest.raises(ValueError):
        m.translate_batch([],target_prefix=[["x"]])

def test_retry_once():
    m=Retry(Fake(["x"]*255,["x","ok"]))
    assert m.translate_batch([],target_prefix=[["x"]])[0].hypotheses==[["x","ok"]]
    assert m.retry
