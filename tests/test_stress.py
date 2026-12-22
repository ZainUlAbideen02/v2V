from v2v.stress import admit

def test_overload():
    tail=0
    withheld=0
    for i in range(1000):
        tail,ok=admit(tail,i*1000,1500)
        withheld+=int(not ok)
        assert tail-i*1000<=3000
    assert withheld>0

def test_idle():
    assert admit(4000,50000,1500)==(51500,True)
