# V2V · Local voice translator

Run `.venv/bin/python -m v2v.product` from the project root and open the printed address in Chrome. Choose the spoken and target languages, check whether you want speech aloud, press **Start microphone** and allow access. Pause briefly between phrases. You can keep talking while it translates. Wait during spoken readback or disable it to keep listening. Stop cancels queued speech and releases the microphone. Ctrl-C shuts down the server.

The microphone page uses Small by default. English and Urdu are initially selected and both can be changed. Audio stays on this Mac. The app holds phrases in memory only. This is an experimental single-user translator. It queues up to two more phrases during translation and pauses input for readback and a 250 ms echo guard. Translations can be wrong.

For the [experimental neural preview](reports/phase-18/neural-upgrade.md) on the prepared Mac, use `.venv/bin/python -m v2v.product --neural-voice ur=matcha,en=en-US/Eleanor`. This example chooses QnVoice Urdu and KittenTTS English. The report includes the complete six-language comparison, required local assets, timing and limitations. Omit the option for eSpeak NG.

For an optional [macOS voice comparison](reports/phase-18/natural-voice.md), list eligible installed voices with `.venv/bin/python -m v2v.native`. For example, launch `.venv/bin/python -m v2v.product --mac-voice en=en-GB,es=es-ES` to choose British English and Spanish from Spain for those targets. Check the voice label before Start. Omit the option to return to eSpeak NG.

[Quiet speech capture](reports/phase-18/quiet-capture.md) adapts to background level and keeps the start of a phrase. Long turns prefer a pause after 12 seconds and split before 15 seconds. Check **What I heard** for missing words, especially in noise or after a correction.

Press **Check meaning** below a translation to see an estimate in the original language. Compare it with **What I heard**. A wrong first transcript can survive a round trip. The check uses the generated audio where possible and labels text-only results. Stop leaves the latest result in this tab. Change languages, restart, leave the page or choose **Clear result** under **What was checked** to discard it.

**Copy for comparison** puts the indicated text on your clipboard. Google Translate opens only if you choose its link. Pasting there shares that text with Google. [Tested routes and limits](reports/phase-18/check-meaning.md).

For the old silent prerecorded research page, use `.venv/bin/python -m v2v.product --replay`. The historical notes below refer to that version. See [microphone verification](reports/phase-18/microphone.md).

## 2026-12-23 UTC · Phase 18 silent rehearsal

[Results and verification](reports/phase-18/README.md) · [Two-tab instructions](reports/phase-18/REHEARSAL.md). Use `.venv/bin/python -m v2v.verify_conversation` for engineering checks. The optional Small profile improves development recognition but costs more processing time. The earlier `.venv/bin/python -m v2v.app` remains available. Device and live delivery gates are closed.

From the repository root run `.venv/bin/python -m v2v.product`, open the printed loopback address and choose **Run local demo**. Ctrl-C stops the app. Use `.venv/bin/python -m v2v.cascade --source vi --target en` for a silent terminal demo. See the [overnight handoff](reports/OVERNIGHT.md). This is an experimental prerecorded build. No live or public approval.


V2V aims to translate ongoing speech. Participants independently choose input and listening languages. Models and measured capabilities determine routes. No fixed pair, preferred market or mandatory English pivot. The three pilot languages describe available development data only.

## Local components

Use the [combined review and commands](reports/COMPONENTS.md) for setup, routes, benchmarks and limitations. [Recognition](reports/phase-3/README.md), [translation](reports/phase-4/README.md) and [synthesis](reports/phase-5/README.md) were reviewed as exploratory baselines. Live output remains on hold. These are isolated components. No end-to-end timing has been measured.

## Historical baseline

 Phase 1 measures FP32 matrix multiplication and synthetic audio handling on Apple silicon. The CLI also checks device visibility. No model, microphone, playback, credentials or dataset is needed. The reviewer accepted Phase 1 at 407dce5.

Start with the [measured results](reports/phase-1/README.md), [project context](PROJECT_CONTEXT.md), [roadmap](ROADMAP.md), [decisions](DECISIONS.md) and [work log](PROGRESS.md).

## Phase 2 · Accepted text pilot and provisional speech

The [evaluation pilot](reports/phase-2/README.md) contains 60 real recordings, 120 multiway text records and 120 linked speech-to-text references across Urdu, Vietnamese and English. The data stays local. Speaker separation is unverified. Review the [source terms](reports/phase-2/SOURCES.md) and [schema](reports/phase-2/SCHEMA.md) before use. Only development rows enter component benchmarks.

With the verified cache, run the commands below offline. For a fresh checkout see the pilot's explicit acquisition step and byte budget.

```zsh
.venv/bin/python -m v2v.evaluation inspect
.venv/bin/python -m v2v.evaluation build
.venv/bin/python -m v2v.evaluation verify
```

## Set up once

Use a native arm64 CPython 3.12 with venv, Git and Xcode Command Line Tools. The tested interpreter was CPython 3.12.16. The selected torch wheel targets macOS 14+ arm64. Check [PyTorch installation guidance](https://pytorch.org/get-started/locally/), [PyPI wheel tags](https://pypi.org/project/torch/#files) and [Apple MPS guidance](https://developer.apple.com/metal/pytorch/) when changing versions.

From the project root in zsh, inspect any existing .venv before using it. With setup approval and **only if .venv is absent**, use the installed interpreter. On the measured Mac the following path is available. Elsewhere set PY to the absolute path of a compatible Python.

```zsh
PY="$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3.12"
"$PY" -c 'import platform; print(platform.python_version(), platform.machine())'
"$PY" -m venv .venv
.venv/bin/python -m pip --version
.venv/bin/python -m pip --isolated install --no-cache-dir --only-binary=:all: --index-url https://pypi.org/simple -r requirements-macos-arm64.txt
.venv/bin/python -m pip check
```

The version snapshot includes pip and transitive packages. The five direct dependencies are in requirements.txt. No global installation or shell activation is needed. Keep the base interpreter available for the lifetime of this venv.

## Tests and Phase 1 benchmarks

Open a native terminal at the checkout root. For historical Phase 1 verification use the matching source at commit 407dce5a6b8ff6ab1e7d80a5bcef67411c52ce83. Later Python files change the digest. Coordinate before changing a shared checkout.

```zsh
.venv/bin/python -m pytest -q
.venv/bin/python -m v2v.diagnostics
.venv/bin/python -m v2v.benchmarks --quick
.venv/bin/python -m v2v.benchmarks
.venv/bin/python -m v2v.verify reports/phase-1/20*.json
```

Each diagnostics or benchmark invocation creates a UTC-stamped JSON file in reports/phase-1/. Quick uses one warm-up and three timed trials. The full run uses five and thirty. Times in the raw arrays are nanoseconds. Lower p50 describes a faster typical observation, while p95 shows the slower tail. RTF divides aggregate timed seconds by synthetic audio seconds. See the report for timing boundaries and interpretation. The verifier expects matching source and passing probes, allowing unavailable MPS. With multiple source versions, select just the matching files. Keep older evidence.

## Troubleshooting

- If torch aborts at import with an Xbyak error, retry in a native terminal with normal hardware access. The restricted runner also blocked sysctl and hid devices. Do not infer missing hardware from that runner.
- Check architecture, pip check and the separate MPS build, runtime and execution fields. An unavailable runtime leaves CPU cases active. Unexpected errors return nonzero. A nonzero fallback setting prevents certification. No fallback or memory limit is set by this project.
- If audio metadata is unavailable, read the reason and check the installed sounddevice wheel. Capability enumeration never opens streams. No permission change is needed for these tests.
- Run modules from the root. A moved or removed Python runtime can invalidate the environment. Inspect it and get approval before installing replacements.

## Earlier experiments retained from main

The original `streaming.py` and `replay.py` demonstrate a scripted number correction with an externally supplied safety boundary. Run `.venv/bin/python -B replay.py` to see simulated positions. The original seven tests run with pytest. The standalone `benchmark.py` measures Windows memory fills and requires Windows APIs. Its old reproduction steps remain in Git history at ab77f33. Use the Mac commands above for this review.

### Phase 13 · 2026-12-23 UTC · Paired model evaluation

Small improves development recognition at higher cost. Keep Tiny and greedy defaults. See [evidence](reports/phase-13/README.md). Live delivery and publication remain closed.

### Phase 14 · 2026-12-23 UTC · Causal shadow comparison

The experimental policy defers all natural histories. Keep it isolated. See [evidence](reports/phase-14/README.md). Live delivery and publication remain closed.

### Phase 15 · 2026-12-23 UTC · Isolated two-way generated media

Use exact synthetic packets on loopback. Physical devices remain unavailable. See [evidence](reports/phase-15/README.md). Live delivery and publication remain closed.

### Phase 16 · 2026-12-23 UTC · Clocked scheduler comparison

Deadline scheduling reduced start drift. Audio debt and sleep interruptions prevent promotion. See [evidence](reports/phase-16/README.md). Live delivery and publication remain closed.

### Phase 17 · 2026-12-23 UTC · Validate the local silent research app

Launch with .venv/bin/python -m v2v.product. The local silent demo passed 181 tests and seven real integrations. Coordinate checkout handoff before edits. See [evidence](reports/phase-17/README.md). Live delivery and publication remain closed.

[Independent handoff for Phases 13–17](reports/PHASES-13-17.md) · 2026-12-23 UTC
