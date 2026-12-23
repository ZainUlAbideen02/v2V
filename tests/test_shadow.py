from v2v.shadow import Shadow,replay,annotations,train
import pytest

def test_causal_retraction():
    w=train()[0]
    for row in annotations():
        events=replay(row,"learned",w)
        assert all(not e["delivery"] for e in events)
        assert replay(dict(row,history=row["history"][:-1]),"learned",w)==events[:-1]
        if row["kind"]=="challenge":
            assert not any(e["delta"] for e in events)
        else:
            assert events[1]["delta"] in row["safe"]
            p=Shadow("en","vi",w)
            for event in row["history"][:-1]:p.push(*event)
            assert p.push("Correction",row["history"][-1][1],10,4000,True)["conflict"]
            with pytest.raises(ValueError):p.push("", "",0,5000)

def test_debt():
    p=Shadow("en","vi",train()[0])
    for event in list(annotations())[-1]["history"]:
        assert not p.push(*event,debt=600)["delta"]
