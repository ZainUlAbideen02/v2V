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

def test_missing_model_no_fallback(monkeypatch):
    from v2v import profiles
    def base(s):
        s.load=s.warm=0
        s.asr=object()
    monkeypatch.setattr(profiles.Stack,"__init__",base)
    monkeypatch.setattr(profiles.Stack,"close",lambda s:None)
    def unavailable():raise FileNotFoundError()
    monkeypatch.setattr(profiles,"Small",unavailable)
    assert list(profiles.Profiles().models)==["tiny"]
    with pytest.raises(ValueError,match="Small unavailable"):profiles.Profiles("small")

def test_phrases_preserve_repeats():
    p=Decision("en","en")
    x="The wind is calm."
    issued=[]
    for n in range(1,5):
        value=" ".join([x]*n)
        issued.append(p.push(value,value,len(units(value)),n)["delta"])
    assert " ".join([x]*3)=="".join(issued)
    assert len(set(p.spans))==3

def test_matched_correction_after_real_commit():
    p=Decision("en","vi")
    for x,y in [("The sky is blue.","Bầu trời xanh."),("The sky is blue. Birds","Bầu trời xanh. Chim")]:
        e=p.push(x,y,len(units(x)),p.seq+1)
    assert e["delta"]
    x+=". No, wait."
    e=p.push(x,y,len(units(x)),3,True)
    assert e["action"]=="FINISH" and not e["delta"] and e["conflict"]

def test_media_denies_nonexistent_grants_and_stale_work(monkeypatch):
    from types import SimpleNamespace
    import threading
    from v2v.languages import Registry
    from v2v.room import Rooms
    from v2v.conversation_rooms import install
    from v2v.media import Media
    codes=dict(xx="xx",yy="yy")
    stack=SimpleNamespace(reg=Registry(codes,codes,codes),models={"tiny":object()},default="tiny")
    monkeypatch.setattr("v2v.room.clips",lambda:[dict(language=k) for k in codes])
    monkeypatch.setattr("v2v.room.routes",lambda reg:[("xx","yy")])
    entered=threading.Event()
    finish=threading.Event()
    def delayed(*args,**kw):
        entered.set()
        finish.wait(3)
        kw["send"](dict(kind="mt",text="obsolete",dst="yy",profile="tiny",generation=0,final=True,ms=0,attempts=[]))
        return {}
    monkeypatch.setattr("v2v.conversation_rooms.run",delayed)
    monkeypatch.setattr("v2v.conversation_rooms.signal",lambda clip:[0])
    rooms=Rooms(stack)
    Media(rooms)
    install(rooms)
    c=rooms.command
    try:
        a=c("create",src="xx",dst="xx")
        b=c("join",room=a["room"],src="yy",dst="yy")
        outsider=c("create",src="yy",dst="yy")
        for op in ("grant","capture","live","listen"):
            with pytest.raises(ValueError):c(op,key=a["key"])
        with pytest.raises(ValueError):c("change",key=a["key"],src="xx",dst="yy",profile="small")
        c("start",key=a["key"])
        assert entered.wait(2)
        c("change",key=b["key"],src="yy",dst="xx")
        c("revoke",key=a["key"])
        finish.set()
        rooms.pool.shutdown()
        for k in b,outsider:assert not c("poll",key=k["key"])["feeds"]
        with pytest.raises(ValueError):c("poll",key=a["key"])
    finally:
        finish.set()
        rooms.close()

def test_clause_requires_independent_revision_and_safe_context():
    x="Rain falls gently."
    y="La lluvia cae suavemente."
    p=Decision("en","es")
    assert not p.clause(x,x)
    p.push(x+" Birds","Los pájaros",0,1000)
    more=x+" Birds sing."
    assert not p.clause(more+" No, wait.",x)
    assert not p.clause(more,"Rain falls")
    assert p.clause(more,x)==x
    e=p.push(more,y,len(units(x)),2000,clause=x)
    assert e["reason"]=="stable_clause" and e["delta"]==y and e["source_end"]==len(units(x))
    assert not p.clause(more,x)
    assert p.push(more+" No!",y,len(units(x)),3000,True)["conflict"]

def test_unassessed_script_and_direction_are_distinct():
    p=Decision("en","en-US")
    assert p.push("A","B",0,10)["reason"]=="unassessed"

def test_preflight_is_purpose_and_generation_scoped():
    from v2v.supervised import Preflight,Scope
    from time import monotonic
    g=Preflight()
    a=dict(room="r",id="a",src="xx",dst="xx",epoch=0)
    b=dict(a,id="b",dst="yy")
    key=Scope("r","a","b","capture","xx","yy",0,0,"unassigned")
    # Isolated mock grant. Even two matching grants cannot attach a device.
    g._expires[key]=monotonic()+1
    checks=g.status(a,[b])
    assert checks[0]["granted"]==1 and not any(r["available"] for r in checks)
    assert not any(r["granted"] for r in checks[1:])
    assert g.status(a,[dict(b,epoch=1)])[0]["granted"]==0
    g.revoke("b")
    assert not g._expires

def test_corrupt_journal_missing_invalid_and_unsafe(tmp_path,monkeypatch):
    from v2v import conversation_report as report
    monkeypatch.setattr(report,"ROOT",tmp_path)
    with pytest.raises(FileNotFoundError):report.result("duo-10.jsonl")
    with pytest.raises(ValueError):report.result("../duo-10.jsonl")
    (tmp_path/"duo-10.jsonl").write_text('{"manifest":"bad"}\n')
    with pytest.raises(ValueError):report.result("duo-10.jsonl")

def test_bad_route_generation_and_delivery():
    from v2v.conversation_score import trace
    event=dict(kind="input_end",delivery=False,id=1,parent=0,end=320,released=320,ms=20,
               uid="u",profile="tiny",generation=0,src="xx",speaker="s")
    row=dict(uid="u",speaker="s",profile="tiny",src="xx",targets=["yy"],generation=0,elapsed=20,
             queue=dict(released=320,rejected=0,high=1,pending=0),frames=320,events=[event])
    trace(row)
    for fields in (dict(generation=1),dict(dst="xy"),dict(delivery=True),dict(ms=0),dict(parent=1)):
        with pytest.raises(ValueError):trace(dict(row,events=[dict(event,**fields)]))

def test_generation_loop():
    from v2v.conversation import generation_loop
    assert generation_loop("begin "+"repeated stretch "*15)
    assert not generation_loop("slowly, slowly, slowly, then faster")
