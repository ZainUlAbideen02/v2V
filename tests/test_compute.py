from unittest.mock import Mock, call

import pytest

from v2v import benchmarks, diagnostics


def test_mps_sync_brackets_timer(monkeypatch):
    trace = Mock()
    monkeypatch.setattr(benchmarks, "perf_counter_ns", trace.clock)
    trace.clock.side_effect = [5, 9]
    assert benchmarks.interval(trace, "mps", 1, 2, 3) == 4
    assert trace.mock_calls == [call.mps.synchronize(), call.clock(),
                                call.mm(1, 2, out=3), call.mps.synchronize(), call.clock()]


def test_real_cpu():
    import torch
    assert diagnostics.operation(torch, "cpu")["status"] == "pass"
    report = {"compute": {"cpu": {"status": "pass"},
                          "mps": {"status": "unavailable", "reason": "mock unavailable"}}}
    benchmarks.matrices(report, quick=True)
    cpu, mps = report["matrix"]["cases"][::2], report["matrix"]["cases"][1::2]
    assert [case["size"] for case in cpu] == [256, 512, 1024]
    assert all(case["status"] == "pass" and case["n"] == 3 for case in cpu)
    assert all(case["status"] == "skipped" for case in mps)


def test_real_mps_if_available():
    import torch
    if not torch.backends.mps.is_available():
        pytest.skip("MPS runtime unavailable")
    probe = diagnostics.compute(torch)
    assert probe["mps"]["status"] == "pass"
    inputs = [torch.eye(16), torch.ones(16, 16)]
    with torch.inference_mode():
        case, _ = benchmarks.trial(torch, "mps", inputs, inputs[1], 1, 2)
    assert case["status"] == "pass" and case["actual_device"].startswith("mps")
