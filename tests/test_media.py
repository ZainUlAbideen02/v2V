import pytest
from types import SimpleNamespace
from v2v.room import Rooms
from v2v.languages import registry
from v2v.media import Track,Media,TONES

def test_track_limits():
    t=Track()
    for i in range(12):t.push(i,b"x")
    with pytest.raises(BufferError):t.push(12,b"x")
    assert t.pull(False)["seq"]==0
    for n in [0,1,40,True]:
        with pytest.raises(ValueError):t.push(n,b"x")

@pytest.mark.parametrize("op",["stop","leave","mute","change","reconnect","revoke","expire"])
def test_media_epoch(op):
    rooms=Rooms(SimpleNamespace(reg=registry()))
    try:
        m=Media(rooms)
        src,dst=rooms.default
        a=rooms.command("create",src=src,dst=dst)
        b=rooms.command("join",room=a["room"],src=src,dst=dst)
        c=rooms.command("create",src=src,dst=dst)
        for p in a,b,c:
            p["grant"]=m.command(p["key"],"generated")["grant"]
        args=dict(key=a["key"],grant=a["grant"],peer=b["id"])
        for p in a,c:
            with pytest.raises(ValueError):m.command(op="subscribe",**dict(args,peer=p["id"]))
        args.update(m.command(op="subscribe",**args))
        with pytest.raises(ValueError):m.command(op="send",seq=0,pcm="other",**args)
        m.command(op="send",seq=0,pcm=TONES[80 if a["id"]<b["id"] else 48],**args)
        k=b["key"]
        if op=="expire":m.grants[k]["until"]=0
        elif op=="revoke":m.command(k,"revoke")
        else:rooms.command(op,key=k,src=src,dst=src)
        with pytest.raises((ValueError,KeyError)):m.command(op="receive",**args)
        assert not m.tracks
    finally:rooms.close()
