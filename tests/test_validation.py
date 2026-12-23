import json
from pathlib import Path
import pytest
from v2v import studies
from v2v.review_kit import kit,validate

def test_blind():
    key,forms=kit(23)
    assert (key,forms)==kit(23)
    assert all("rate" not in x and not x["transcription"] for x in forms)

def test_groups():
    r=dict(id="1",source="a",speaker="b",family="family",split="train",content_hash="1",
        consent=True,license="test",provenance="artificial",delete_by="2026-12-28")
    validate([r])
    for field in ("source","speaker","family","content_hash"):
        other=dict(r,id="2",source="c",speaker="d",family="other",content_hash="2",split="evaluation")
        other[field]=r[field]
        with pytest.raises(ValueError):validate([r,other])
    with pytest.raises(ValueError):validate([dict(r,consent=False)])

def test_corrupt(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    source=Path("probe")
    source.write_text("test")
    studies.save(15,["artificial"],["probe"],"test")
    studies.verify(15)
    dest=Path("reports/phase-15/summary.json")
    doc=json.loads(dest.read_bytes())
    doc["result"]["count"]=2
    dest.write_text(json.dumps(doc))
    with pytest.raises(ValueError):studies.verify(15)
    next(studies.ROOT.glob("*.json")).unlink()
    with pytest.raises(FileNotFoundError):studies.verify(15)
