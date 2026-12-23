import pytest
from v2v.consent import Consent

def test_refuse_and_fallback():
    c=Consent()
    assert not c.check("demo","A")
    assert c.profile("vi",{"vi":"generic"})=="generic"
    with pytest.raises(ValueError):
        c.profile("vi-VN",{"vi":"generic"})
    with pytest.raises(PermissionError):
        c.preserve()

def test_revoke():
    c=Consent()
    c.grant("synthetic","A",5)
    assert not c.check("synthetic","B")
    c.pending.add("mock")
    c.withdraw()
    assert not c.pending and c.scope is None

def test_expiry():
    c=Consent(clock=lambda:0)
    c.grant("demo","B",5)
    assert c.check("demo","B")
    c.pending.add("example")
    c.clock=lambda:5
    assert not c.check("demo","B") and not c.pending
    with pytest.raises(PermissionError):
        c.preserve()
