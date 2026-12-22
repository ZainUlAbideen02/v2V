import numpy as np
from v2v.cascade import Causal, release

def test_reviewer():
    assert not release("Do not open the door.","Abre la puerta.","en","es")["delivery"]

def test_revision():
    for x,y in [("猫猫","犬"),("no no.","no"),("نہیں","ہاں")]:
        responses=iter([x,x,y])
        r=Causal(lambda a,l:(next(responses),l),"s","en",.02)
        for i in range(3):
            e=r.push(np.ones(320),320*i)[0]
        assert e["conflict"] and e["stable_text"]=="" and not e["stable"]
        r.cancel()
        assert not r.flush()

def test_no_future_and_no_reference():
    from v2v.live import Session
    def see(suffix):
        heard=[]
        def backend(x,lang):
            heard.append(x.copy())
            return "sample",lang
        r=Causal(backend,"x","vi",.02)
        x=np.r_[np.ones(320),suffix]
        r.push(x[:320],0)
        assert len(heard)==1 and len(heard[0])==320
        return heard[0]
    assert np.array_equal(see([3]),see([4]))

def test_bad_trace():
    import pytest
    from v2v.audit_runs import check
    with pytest.raises(ValueError):
        check(dict(events=[dict(id=1,parent=1,ms=1)],rate=16000,frames=5,queue=dict(drops=0)))
