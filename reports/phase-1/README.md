# Phase 1 · Mac baseline for independent review

**Implementation checks passed. Independent review pending.** On this run the CPU had lower warmed median times for 256 and 512. MPS had a lower warmed median for 1024. Device selection for speech workloads remains open.

## Evidence

[Diagnostics](20261222T191726510392Z-diagnostics.json) · [Quick smoke test](20261222T191727644242Z-quick.json) · [Full run](20261222T191728859183Z-full.json) · [Test summary](review.json) · [Pinned environment](../../requirements-macos-arm64.txt)

Run starts were 2026-12-22 at 19:17:26, 19:17:27 and 19:17:28 UTC. Each ID is the corresponding filename stem. HEAD was ab77f3347fa830f8a2c4be69360f19e43d697248 with uncommitted Mac changes. The measured source SHA-256 was `d7adaf3ece3a9a16d48626d4e0417cab78d1629031b96b5a701a1ab1438ffd0c`. The verifier hashes sorted v2v/*.py, tests/*.py and requirements*.txt paths and contents separated by NUL bytes. The seven upstream tests are identified by the unchanged base revision.

Native arm64 CPython 3.12.16 on macOS 27.3, MacBookPro18,1, M1 Pro, 10 physical and 10 logical cores. Diagnostics sampled 13.80 GiB available out of 32 GiB unified memory and 391.44 GiB free on the project volume. PyPI dependencies were torch 2.16.0, numpy 2.5.5, psutil 7.2.2, sounddevice 0.5.6 and pytest 9.2.0 with pip 26.3.

MPS build and runtime checks were true. Squaring [2, 3] returned [4, 9] on cpu and mps:0. The fallback variable was unset. Audio enumeration found three mono inputs and two stereo outputs at 48 kHz, with default indices 1 and 2 respectively. No audio stream was opened. Device names were excluded.

## Full matrix run

All times below are milliseconds. Each row has one first call, five additional warm-ups and 30 measured multiplies. Quick used one warm-up and three measurements. PyTorch reported 8 CPU threads and 10 interop threads.

| Square size | Device | First | p50 | p95 | RSS sample MiB |
|---:|---|---:|---:|---:|---:|
| 256 | CPU | 0.079458 | 0.031813 | 0.032963 | 374.95 |
| 256 | MPS | 22.192666 | 0.344104 | 0.874918 | 381.77 |
| 512 | CPU | 0.208958 | 0.134500 | 0.143472 | 385.83 |
| 512 | MPS | 5.384417 | 0.374834 | 0.462287 | 389.80 |
| 1024 | CPU | 1.341458 | 1.221750 | 1.290034 | 406.91 |
| 1024 | MPS | 8.392916 | 0.798646 | 1.183635 | 424.09 |

The CPU generator resets to seed 1729 per size. Both devices use the same two FP32 matrices uniform on [-1,1). First means the first multiply for that shape and device after import, the square probe, allocation and input placement. Later shapes can benefit from earlier initialization. Inference mode wraps torch.mm with a preallocated output. MPS synchronization precedes the start timestamp and completes before the stop timestamp. The interval includes dispatch and completion. Setup, transfers, output checks and file writes are outside it.

Final results were finite on the requested devices. Mean and maximum absolute differences versus each first CPU result were zero for all six cases. Acceptance was |difference| ≤ 0.0001 + 0.0001 × |reference|. Raw perf_counter_ns samples use linear interpolation at (n−1)q after sorting. Divide by one million for milliseconds.

Memory samples follow each timed block. At 1024 MPS, current allocation was 12 MiB, driver allocation 40.39 MiB and recommended maximum 26,800,603,136 bytes. These are observations of shared memory, without peak tracking. Do not sum them as separate pools.

## Full synthetic run

| Mono rate | Full + tail samples per frame | Frames | p50 µs | p95 µs | RTF | Timed drops |
|---|---|---:|---:|---:|---:|---:|
| 48 kHz | 960 + 480 tail | 3,001 | 5.625 | 6.208 | 0.000293399 | 0 |
| 16 kHz | 320 + 160 tail | 3,001 | 4.375 | 4.792 | 0.000227716 | 0 |

Each independent 440 Hz tone represents 60.01 seconds offline, with 3,000 complete 20 ms frames and one unpadded 10 ms tail. Quick represents 1.01 seconds per rate. Each interval covers PCM16 → float32 → rounded, clipped PCM16 and one indexed push/pop on a capacity-eight FIFO. Generation, slicing, order checks and exact sample comparisons occur outside the timer. RTF is summed interval seconds divided by represented seconds. No sleeping or resampling. A separate capacity-two check dropped exactly the oldest of three frames per rate.

## Reproduce and challenge

Follow the [setup instructions](../../README.md) in a native terminal. The restricted runner blocked sysctl, hid audio devices and aborted torch import with an Xbyak error. Retrying with native hardware access resolved all three. No system changes were needed.

```zsh
.venv/bin/python -m pip check
.venv/bin/python -m pytest -q
.venv/bin/python -m v2v.diagnostics
.venv/bin/python -m v2v.benchmarks --quick
.venv/bin/python -m v2v.benchmarks
.venv/bin/python -m v2v.verify reports/phase-1/20*.json
```

34 passed in 1.39 s, zero failed and zero skipped. Seven existing tests cover scripted replay and framing. The 27 new tests include real CPU and conditional MPS checks, both executed. Missing devices, execution failures, fallback and permission errors were simulated. All three JSON files passed recalculation.

Check identity of the source, tensor placement, synchronization boundaries, raw percentiles, overflow losses and RTF independently. Does the relative ordering recur under different system load? Are the tolerances appropriate on another supported Mac? This short run establishes neither microphone latency nor sustainable speech throughput, translation quality, end-to-end delay or model suitability. No models or datasets were downloaded. Stop here for review.
