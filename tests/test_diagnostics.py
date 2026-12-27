import json
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from v2v import diagnostics, report


def backend():
    mps = Mock()
    mps.is_built.return_value = True
    mps.is_available.return_value = True
    return SimpleNamespace(backends=SimpleNamespace(mps=mps))


@pytest.mark.parametrize("built", [False, True])
def test_unavailable_mps(monkeypatch, built):
    torch = backend()
    torch.backends.mps.is_built.return_value = built
    torch.backends.mps.is_available.return_value = False
    op = Mock(return_value={"status": "pass"})
    monkeypatch.setattr(diagnostics, "operation", op)
    result = diagnostics.compute(torch)
    assert result["built"] is built and result["available"] is False
    assert result["mps"]["status"] == "unavailable"
    op.assert_called_once_with(torch, "cpu")


def test_mps_execution_failure_never_retries_cpu(monkeypatch):
    monkeypatch.delenv("PYTORCH_ENABLE_MPS_FALLBACK", raising=False)
    op = Mock(side_effect=[{"status": "pass"}, RuntimeError("private details")])
    monkeypatch.setattr(diagnostics, "operation", op)
    result = diagnostics.compute(backend())
    assert [call.args[1] for call in op.call_args_list] == ["cpu", "mps"]
    assert result["cpu"]["status"] == "pass"
    assert result["mps"]["status"] == "fail" and report.has_failure(result)
    assert "private" not in json.dumps(result)


def test_fallback_cannot_pass(monkeypatch):
    monkeypatch.setenv("PYTORCH_ENABLE_MPS_FALLBACK", "1")
    monkeypatch.setattr(diagnostics, "operation", Mock(return_value={"status": "pass"}))
    assert diagnostics.compute(backend())["mps"]["status"] == "fail"


def test_audio_metadata_only(monkeypatch):
    device = dict(name="private", max_input_channels=1, max_output_channels=2,
                  default_samplerate=48000)
    sd = SimpleNamespace(query_devices=lambda: [device], default=SimpleNamespace(device=[0, 0]))
    monkeypatch.setitem(sys.modules, "sounddevice", sd)
    data = diagnostics.audio_devices()
    assert "private" not in json.dumps(data)
    assert data["default_input"] == data["default_output"] == 0
    assert data["devices"][0]["output_channels"] == 2


def test_no_library_or_devices(monkeypatch):
    monkeypatch.setitem(sys.modules, "sounddevice", None)
    missing = diagnostics.audio_devices()
    monkeypatch.setitem(sys.modules, "sounddevice", SimpleNamespace(query_devices=lambda: []))
    empty = diagnostics.audio_devices()
    assert missing["status"] == empty["status"] == "unavailable"
    assert missing["reason"] != empty["reason"]


@pytest.mark.parametrize("error,status", [(PermissionError, "skipped"), (RuntimeError, "fail")])
def test_audio_errors(monkeypatch, error, status):
    sd = SimpleNamespace(query_devices=Mock(side_effect=error("private")))
    monkeypatch.setitem(sys.modules, "sounddevice", sd)
    data = diagnostics.audio_devices()
    assert data["status"] == status
    assert "private" not in json.dumps(data)


def test_report_preserves_failure_and_cannot_overwrite(tmp_path, monkeypatch):
    monkeypatch.setattr(report, "REPORTS", tmp_path)
    data = report.start("quick", "benchmarks")
    data["matrix"] = {"cases": [{"status": "fail"}, {"status": "skipped"}]}
    assert report.save(data) == 1
    loaded = json.loads(next(tmp_path.glob("*.json")).read_text())
    assert loaded["status"] == "fail" and loaded["matrix"] == data["matrix"]
    assert loaded["command"].endswith("--quick") and len(loaded["source_sha256"]) == 64
    with pytest.raises(FileExistsError):
        report.save(data)


def test_source_digest_includes_dependency_pins(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "requirements").mkdir()
    for path in (tmp_path / "requirements.txt", tmp_path / "requirements" / "neural.txt"):
        before = report.source_digest()
        path.write_text("example==1\n")
        assert report.source_digest() != before
        pinned = report.source_digest()
        path.write_text("example==2\n")
        assert report.source_digest() != pinned
