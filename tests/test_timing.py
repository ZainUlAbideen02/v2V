import pytest
from v2v.timing import Controller,toy
from v2v.regressions import CASES

@pytest.mark.parametrize("case",CASES)
def test_no_critical_release(case):
    _,src,dst,partial,final,t1,t2=case
    p=Controller("adaptive",src,dst)
    for i in range(2):
        assert not p.push(partial,t1,12,4000)["delta"]
    assert p.push(final,t2,24,5000,True)["delta"]==t2

def test_benign_then_reversal():
    p=Controller("adaptive","en","en")
    t="the lake is calm."
    p.push(t,t,16,10)
    assert p.push(t+" birds sing",t+" birds sing",16,20)["delta"]==t
    assert p.push("not","not",3,30,True)["conflict"]
    assert p.fixed==t
    with pytest.raises(ValueError):
        p.push(t,t,0,50)

def test_shadow_only():
    assert toy()==toy()
    for t in ("下午三點。","دائیں۔","Dr. May","12:30","Mina Mina","gehen darf ich nicht"):
        p=Controller("adaptive","de","ja")
        p.push(t,t,12,10)
        assert not p.push(t,t+"。",12,20)["delta"]
