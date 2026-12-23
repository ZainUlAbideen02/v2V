import pytest
from v2v.matched import metrics,summary

def test_deadline_failures():
    row=dict(index=0,start=0,due=0,finish=1,wall=1,error="busy")
    assert metrics([row])["deferred"]==1
    with pytest.raises(ValueError):metrics([dict(row,due=1)])

def test_interrupted():
    rows=[dict(index=i,start=i*3840,due=i*3840,finish=i*3840+1,wall=i*3840+5001,error="busy") for i in range(16)]
    r=summary([dict(mode="candidate",minutes=1,load=0,warm=0,digest="test",stamp=1,rows=rows)])["candidate1"]
    assert not r["complete"] and not r["windows"]
