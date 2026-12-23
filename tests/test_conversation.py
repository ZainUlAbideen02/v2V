"""Regression probes include the independent reviewer's two-event example."""
import pytest
from v2v.live import units
from v2v.intent import Decision, resources

A,B="The door is open.","Cửa đang mở."
SUFFIXES=[" No wait.", " No, wait.", " No. Wait.", " No! Wait.", " No… wait.",
          ' “NO!”', '—No', " Ｎｏ,", " n\u200bo,", " N o!", " don’t", " isn't", " ۵", " ١",
          " 25 kg", " kilos", " Mina", " maybe", " not yet", " نہ", " 不是"]

@pytest.mark.parametrize("extra",SUFFIXES)
@pytest.mark.parametrize("end",[False,True])
def test_correction(extra,end):
    p=Decision("en","vi")
    p.push(A,B,len(units(A)),1000)
    e=p.push(A+extra,B+" Khoan đã.",len(units(A)),2000,end)
    assert not e["delta"] and not e["delivery"] and e["action"] in ("WAIT","FINISH")
    assert e["reason"] in ("critical","unassessed") and e["source_end"]==0

@pytest.mark.parametrize("a,b,x,y,more,translated",[
    ("en","vi","The sun is warm.","Nắng rất ấm."," Birds sing."," Chim hót."),
    ("vi","en","Trời rất đẹp.","Today is beautiful."," Chim hót."," Birds sing."),
    ("ur","en","موسم اچھا ہے۔","The weather is fine."," ہوا چلتی ہے۔"," Wind blows."),
    ("en","en","Rain falls softly","Rain falls softly"," softly"," softly"),
    ("ja","ja","花が咲いた。","花が咲いた。","風が吹く","風が吹く")])
def test_positive(a,b,x,y,more,translated):
    p=Decision(a,b)
    p.push(x,y,len(units(x)),100)
    e=p.push(x+more,y+translated,len(units(x)),200)
    assert e["action"]=="COMMIT" and e["delta"]==y and not e["delivery"]
    assert e["source_end"]==len(units(x)) and e["reason"]=="agreement"
    assert not p.push(x+more,y+translated,len(units(x)),201)["delta"]

def test_registry_extension_and_unknown():
    from v2v.languages import Registry
    reg=Registry({"xx":"xx"},{"xx":"xx","en":"en"},{"en":"en"})
    hints=resources()
    def probe(p):
        p.push("Today is sunny.","Today is sunny.",15,1)
        return p.push("Today is sunny. Clouds","Today is sunny. Clouds",15,2)
    assert probe(Decision("xx","en",reg))["reason"]=="unassessed"
    assert probe(Decision("xy","en",reg))["reason"]=="unsupported"
    hints["xx"]=hints["en"]
    assert probe(Decision("xx","en",reg,hints))["delta"]

def test_future_and_immutable():
    prefix=[("Rain falls softly","Rain falls softly",0,100),
            ("Rain falls softly today","Rain falls softly today",17,200)]
    def play(tail):
        p=Decision("en","en")
        out=[p.push(*a) for a in prefix]
        end=p.push(tail,tail,len(units(tail)),300,True)
        assert not p.push(tail,tail,len(units(tail)),301,True)["delta"]
        return out,end,p
    a,b,p=play("Rain falls softly today outside")
    c,d,q=play("Rain falls softly today. No, wait.")
    assert a==c and a[1]["delta"]=="Rain falls softly"
    assert d["conflict"] and not d["delta"] and q.anchor==a[1]["delta"]
    assert b["delta"]==" today" and p.spans==[(0,17,0,17),(17,23,17,23)]

def test_non_space_and_backlog():
    from v2v.intent import risk
    hints=resources()
    assert risk("来ない。",hints["ja"])=="critical"
    assert risk("không!",hints["vi"])=="critical"
    assert risk("اچھا نہیں۔",hints["ur"])=="critical"
    p=Decision("en","en")
    p.push("Rain falls softly","Rain falls softly",0,10)
    assert p.push("Rain falls softly today","Rain falls softly today",17,20,debt=2000)["reason"]=="backlog"

def test_word_boundary_and_punctuation_revision():
    for tail,expected in [(" today","Rain falls softly"),("ish","")]:
        p=Decision("en","en")
        x="Rain falls softly"
        p.push(x+".",x+".",0,1)
        assert p.push(x+tail,x+tail,len(units(x)),2)["delta"]==expected

def test_receiver_route_duplicate_and_cancellation():
    import threading
    from v2v.conversation import Receiver
    stop=threading.Event()
    r=Receiver(("u","s",1,"xx"),stop)
    emitted=[]
    args=[[(b"\x00\x04"*2400,0,0)],lambda:5,lambda kind,**k:emitted.append((kind,k))]
    with pytest.raises(ValueError):r.consume(("u","x",1,"xx"),1,*args)
    r.consume(r.route,1,*args)
    assert [k for k,_ in emitted]==["pcm","playable","consumed"]
    assert emitted[-1][1]["samples"]==2400
    with pytest.raises(ValueError):r.consume(r.route,1,*args)
    stop.set()
    with pytest.raises(InterruptedError):r.consume(r.route,2,*args)

def test_silence_and_slow_receiver():
    import threading
    from v2v.conversation import Receiver
    for speed in (.5,2):
        r=Receiver("route",threading.Event(),speed)
        with pytest.raises(ValueError):
            r.consume("route",1,[(bytes(5000),0,0)],lambda:0,lambda *a,**kw:None)
        r.consume("route",2,[(b"\x00\x04"*22050,0,0)],lambda:0,lambda *a,**kw:None)
        assert r.tail==1000/speed
