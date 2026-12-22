from types import SimpleNamespace
import threading,time
import pytest
from v2v.languages import Registry
from v2v.room import Rooms
from v2v.transport import server
from v2v.duplex import client
from urllib.error import HTTPError
from urllib.request import Request,urlopen

@pytest.fixture
def service(monkeypatch):
    codes=dict(en="en",vi="vi")
    reg=Registry(codes,codes,codes)
    monkeypatch.setattr("v2v.room.clips",lambda:[dict(language=k) for k in codes])
    monkeypatch.setattr("v2v.room.routes",lambda reg:[("en","vi")])
    monkeypatch.setattr("v2v.room.signal",lambda c:None)
    def run(*args,**kw):
        kw["stop"].wait(.05)
        kw["send"](dict(kind="mt",dst="vi",text="private",final=True,ms=20))
        return dict(calls=1,events=[],elapsed=1,queue=dict(backlog_ms=1))
    http=server(SimpleNamespace(reg=reg,run=run),{})
    threading.Thread(target=http.serve_forever,daemon=True).start()
    yield http
    http.shutdown()
    http.server_close()
    http.rooms.close()

def test_revocation(service):
    c=client(service)
    p=c("solo",src="en",dst="vi")
    k=p["key"]
    c("start",key=k)
    c("mute",key=k)
    time.sleep(.08)
    assert not c("poll",key=k)["feeds"]
    with pytest.raises(HTTPError):
        c("start",key=k)
    c("reconnect",key=k)
    with pytest.raises(HTTPError):
        c("poll",key=k)

def test_host_and_origin(service):
    base=f"http://127.0.0.1:{service.server_port}"
    for path in ["/control","/../private/"]:
        with pytest.raises(HTTPError):
            urlopen(Request(base+path,data=b"{}" if path=="/control" else None))

def test_change_listener(service):
    c=client(service)
    p=c("create",src="en",dst="vi")
    q=c("join",src="vi",dst="vi",room=p["room"])
    s=c("join",src="vi",dst="vi",room=p["room"])
    other=c("create",src="en",dst="vi")
    c("start",key=p["key"])
    c("change",key=q["key"],src="vi",dst="en")
    time.sleep(.1)
    assert not c("poll",key=q["key"])["feeds"]
    assert not c("poll",key=other["key"])["feeds"]
    assert c("poll",key=s["key"])["feeds"][p["id"]]["target"]=="private"
    c("leave",key=p["key"])
    assert not c("poll",key=s["key"])["feeds"]
