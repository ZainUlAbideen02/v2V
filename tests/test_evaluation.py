"""Generated PCM and invented prompts only. No corpus files or network."""
import io
import json
import struct
import wave
from unittest.mock import MagicMock, Mock

import numpy as np
import pytest

from v2v import evaluation as ev
from v2v.acquire import LIMIT, LOCALES, REV, SPLITS, cached, download, encode, sha
from v2v.corpus import Invalid, audit, row, validate, wav


def tone(freq=331, rate=16000):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as out:
        out.setparams((1, 2, rate, 0, "NONE", ""))
        out.writeframes((10000 * np.sin(np.arange(8000) * freq * 2 * np.pi / rate)).astype("<i2").tobytes())
    return buf.getvalue()


def spoken(folder, blob=None, split="dev", align="one", speaker=None):
    blob = tone() if blob is None else blob
    meta = wav(blob, 8000)
    meta["path"] = "audio/" + meta["source_sha256"] + ".wav"
    path = folder / meta["path"]
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(blob)
    return row("asr", split, align, "ur_pk", "مت کھولو " + align, audio=meta, speaker=speaker)


def parallel(split="dev", align="one", reverse=False):
    args = ["ur_pk", "کیا یہ ۲ ہے؟", "vi_vn", "Đây có phải là ۲ không?"]
    if reverse:
        args = args[2:] + args[:2]
    return row("mt", split, align, *args)


def test_unicode_and_reversed_direction(tmp_path):
    pair = [parallel(), parallel(reverse=True)]
    assert audit(pair)["components"] == 1
    for r in pair:
        validate(r, tmp_path)
        assert json.loads(encode(r)) == r
        assert r["transcript"].encode() in encode(r)
        assert r["tags"]["question"] == r["tags"]["number"] == "provisional"
    assert pair[0]["id"] != pair[1]["id"]


@pytest.mark.parametrize("key,value", [
    ("license", ""), ("revision", "main"), ("language", "zz"), ("task", "auto"),
    ("translation", " "), ("transcript", None), ("alignment", ""), ("split", "train"),
    ("reference", "machine"), ("verification", None), ("provenance", ""),
    ("target_language", "ur")])
def test_invalid_text(tmp_path, key, value):
    with pytest.raises(Invalid):
        validate({**parallel(), key: value}, tmp_path)


def test_missing_fields_and_task_contracts(tmp_path):
    good = spoken(tmp_path)
    validate(good, tmp_path)
    for field in good:
        incomplete = good.copy()
        del incomplete[field]
        with pytest.raises(Invalid):
            validate(incomplete, tmp_path)
    for r in ({**good, "transcript": ""}, {**good, "audio": None}, {**good, "translation": "x"},
              row("speech_translation", "dev", "a", "ur_pk", "x", "vi_vn", "y"),
              row("speech_translation", "dev", "a", "ur_pk", "x", "vi_vn", "", good["audio"])):
        with pytest.raises(Invalid):
            validate(r, tmp_path)


@pytest.mark.parametrize("key,value", [("seconds", 1.2), ("rate", 48000), ("frames", 1),
                                       ("channels", 2), ("format", "mp3"), ("path", "../other.wav"),
                                       ("path", "/tmp/a.wav"), ("decoded_sha256", "wrong")])
def test_metadata_and_traversal(tmp_path, key, value):
    item = spoken(tmp_path)
    item["audio"][key] = value
    with pytest.raises(Invalid):
        validate(item, tmp_path)


def test_corrupt_truncated_silence_clipping_and_rate():
    good = tone()
    for blob in (b"bad", good[:-1], tone(0), tone(rate=8000), good[:44] + b"\xff\x7f" * 8000):
        with pytest.raises(Invalid):
            wav(blob, 8000)


def test_nonfinite_float():
    data = np.full(8000, np.nan, dtype="<f4").tobytes()
    fmt = struct.pack("<HHIIHH", 3, 1, 16000, 64000, 4, 32)
    blob = b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVEfmt " + struct.pack("<I", 16)
    with pytest.raises(Invalid, match="nonfinite"):
        wav(blob + fmt + b"data" + struct.pack("<I", len(data)) + data, 8000)


@pytest.mark.parametrize("new_header", [True, False])
def test_duplicate_audio(tmp_path, new_header):
    blob = tone()
    first = spoken(tmp_path, blob)
    if new_header:
        blob = blob[:4] + struct.pack("<I", len(blob)) + blob[8:] + b"JUNK\0\0\0\0"
    second = spoken(tmp_path, blob, "test", "two")
    assert (first["audio"]["source_sha256"] != second["audio"]["source_sha256"]) == new_header
    with pytest.raises(Invalid, match="duplicate clip"):
        audit([first, second])


def test_speaker_unknown_and_shared(tmp_path):
    rows = [spoken(tmp_path), spoken(tmp_path, tone(333), "test", "two")]
    assert audit(rows)["speaker_overlap"] is None
    with pytest.raises(Invalid):
        audit(rows, certify=True)
    rows[0]["speaker"] = rows[1]["speaker"] = "group-a"
    with pytest.raises(Invalid, match="cross-split"):
        audit(rows)
    rows[1]["speaker"] = "group-b"
    assert audit(rows, certify=True)["speaker_certified"]
    assert audit(rows[:1])["cross_split"] == "unavailable"


def test_reversed_leak_and_normalization():
    with pytest.raises(Invalid, match="cross-split"):
        audit([parallel(), parallel("test", reverse=True)])
    other = parallel("test", "two", True)
    other["transcript"] = "  " + other["transcript"].upper()
    other["translation"] = "different"
    with pytest.raises(Invalid, match="cross-split"):
        audit([parallel(), other])


def test_empty_duplicate_and_inconsistent():
    with pytest.raises(Invalid, match="empty"):
        audit([])
    with pytest.raises(Invalid, match="duplicate id"):
        audit([parallel(), parallel()])
    with pytest.raises(Invalid, match="inconsistent"):
        audit([parallel(), {**parallel(reverse=True), "translation": "different"}])


def test_unlinked_speech(tmp_path):
    ref = spoken(tmp_path)
    r = row("speech_translation", "dev", "one", "ur_pk", ref["transcript"],
            "vi_vn", "Một", audio=ref["audio"])
    validate(r, tmp_path)
    with pytest.raises(Invalid, match="unlinked"):
        audit([r])
    assert audit([ref, r])["duplicate_clips"] == 0


def test_shuffled_input_determinism():
    indices, recordings = {}, {}
    for i, split in enumerate(SPLITS):
        for j, code in enumerate(LOCALES):
            names = [f"{i}{j}{n}" for n in range(4)]
            clips = {name: tone(300 + i * 20 + j * 4 + n) for n, name in enumerate(names)}
            ids = {name: (split + str(n), 8000) for n, name in enumerate(names)}
            text = {k: k + code for k, _ in ids.values()}
            indices[split, code] = (ids, text)
            recordings[split, code] = clips
    before = ev.select(indices, recordings, 2)
    shuffled = {k: dict(reversed(v.items())) for k, v in reversed(recordings.items())}
    after = ev.select(dict(reversed(indices.items())), shuffled, 2)
    assert ev.lines(before[0]) == ev.lines(after[0])
    assert before[2] == after[2]
    assert audit(before[0])["content_overlap"] == 0


def test_offline_snapshot_corruption(tmp_path, monkeypatch):
    r = spoken(tmp_path)
    audio = r["audio"]["path"]
    clips = {audio: (tmp_path / audio).read_bytes()}
    monkeypatch.setattr(ev, "derive", lambda root: ([r], clips, [], {}))
    first = ev.snapshot(tmp_path, build=True)
    assert ev.snapshot(tmp_path, build=True) == first
    path = next(tmp_path.rglob("manifest.jsonl"))
    path.write_bytes(b"")
    with pytest.raises(Invalid, match="snapshot mismatch"):
        ev.snapshot(tmp_path, build=True)


def test_cache_integrity_even_when_online(tmp_path, monkeypatch):
    key = "ur_pk/dev.tsv"
    path = tmp_path / REV / key
    path.parent.mkdir(parents=True)
    path.write_bytes(b"corrupt")
    network = Mock()
    monkeypatch.setattr("v2v.acquire.download", network)
    with pytest.raises(ValueError, match="integrity"):
        cached(key, tmp_path, fetch=True, expected=sha(b"valid"))
    network.assert_not_called()


def simulated_http(payload, status=200, **headers):
    stream = io.BytesIO(payload)
    stream.status, stream.headers = status, headers
    client = Mock()
    client.open.return_value = stream
    return client


def test_mock_stream_and_total_caps(tmp_path):
    url = "https://example.invalid/mock"
    with pytest.raises(ValueError):
        download(url, 5, root=tmp_path, opener=simulated_http(b"x" * 100))
    assert json.loads((tmp_path / "bytes.json").read_bytes()) == 5
    with pytest.raises(ValueError, match="budget"):
        download(url, LIMIT, root=tmp_path, opener=Mock())
    with pytest.raises(ValueError, match="oversized"):
        download(url, 5, root=tmp_path, opener=simulated_http(b"x", **{"Content-Length": "6"}))
    with pytest.raises(ValueError, match="range"):
        download(url, 5, prefix=True, root=tmp_path, opener=simulated_http(b"x" * 5))
    client = simulated_http(b"12345", 206, **{"Content-Range": "bytes 0-4/100"})
    assert download(url, 5, prefix=True, root=tmp_path, opener=client) == b"12345"
    assert json.loads((tmp_path / "bytes.json").read_bytes()) == 10


def test_opt_in_and_sanitized_failure(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(ev, "ROOT", tmp_path)
    with pytest.raises(SystemExit):
        ev.main(["acquire"])
    assert ev.main(["verify"]) == 1
    assert str(tmp_path) not in capsys.readouterr().out


def test_mock_aborted_transfer_keeps_reservation(tmp_path):
    client = Mock()
    response = MagicMock()
    response.headers = {}
    response.read.side_effect = OSError("interrupted")
    client.open.return_value = response
    with pytest.raises(OSError):
        download("https://example.invalid/mock", 512, root=tmp_path, opener=client)
    assert json.loads((tmp_path / "bytes.json").read_bytes()) == 512


def test_permissionless_offline_build_and_rejection(tmp_path, monkeypatch, capsys):
    r = spoken(tmp_path)
    audio = r["audio"]["path"]
    clips = {audio: (tmp_path / audio).read_bytes()}
    monkeypatch.setattr(ev, "derive", lambda root: ([r], clips, [], {}))
    monkeypatch.setattr(ev, "ROOT", tmp_path)
    assert ev.main(["build"]) == 0
    assert ev.main(["audit", "--certify-speakers"]) == 1
    assert "speaker certification unavailable" in capsys.readouterr().out


def test_inconsistent_index_fails_before_selection(tmp_path):
    path = tmp_path / "fake.tsv"
    path.write_text("1\ta.wav\tA\tx\tx\t8000\tx\n1\tb.wav\tB\tx\tx\t8000\tx\n")
    with pytest.raises(Invalid, match="ambiguous"):
        ev.index(path)
