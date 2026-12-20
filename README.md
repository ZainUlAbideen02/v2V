# V2V

General-purpose streaming voice translation. Phase 1 checks local hardware, audio framing and token timing.

## Try the timing controller

Run `python -B replay.py` and `python -B -m unittest discover -v` with Python 3.12. These commands work without a GPU or external packages.

The replay feeds synthetic silence in irregular chunks and supplies scripted English translation hypotheses for an Urdu sentence. The proposed amount changes from 15 to 50. The controller releases the agreed prefix and holds the number until final approval. Times are positions in the simulated stream. No speech model, microphone or speaker is involved.

The planned path is audio framing, speech detection, streaming recognition, incremental translation, timing decisions, then speech synthesis. See [the roadmap](ROADMAP.md) for milestones.

## Reproduce the local checks

Use Windows x64, Python 3.12 and the existing NVIDIA driver with nvidia-smi on PATH. No packages, models or API keys are required. From the root, if .venv is absent, use an installed Python 3.12 interpreter with `-m venv --without-pip .venv`. Do not reuse another project's environment.

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -v
.\.venv\Scripts\python.exe -I benchmark.py
```

The benchmark enumerates WinMM devices without opening streams. It replaces reports/local/hardware.json and hardware.md on success. Names may be truncated by WinMM. Raw reports stay local.

The CPU and GPU fill 32 MiB in their own memory. Each timed CUDA fill synchronizes. Verification copies are outside the timed loop. The first call, ten warmups and 100 timed calls are measured separately. P95 uses nearest rank. Effective GB/s counts bytes filled per second. The extra 256-element FP32 CUDA test checks correctness only. These tests measure neither speech latency nor model capacity.

PCMFrames buffers incomplete 20 ms frames. PrefixGate compares successive token lists and requires an external safety boundary. Only pass final=True when all remaining tokens are approved. A conflict requires caller intervention. The gate does not infer meaning or translate speech.
