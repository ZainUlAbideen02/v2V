# Progress

## 2026-12-22 UTC · Inspection and setup

- Verified the intended Mac workspace with pwd -P and ls -la. Only the private brief existed. No local or enclosing Git history. Checked git rev-parse, status, remote names and Git 2.54.0. Initialized with git init -b main and git switch -c phase-1/mac-baseline.
- Checked sw_vers, uname -m, sysctl, df -h ., filtered system_profiler audio fields, xcode-select and pkgutil. Native checks confirmed macOS 27.3, M1 Pro, 10 cores and 32 GiB. Command Line Tools 27.3.0.0.1796019205 present. brew, uv, ffmpeg and ffprobe were absent and unnecessary. The default Apple Python was 3.9.6 with pip 21.2.4.
- Selected the existing native CPython 3.12.16 and pip 26.3. No existing venv. With explicit installation approval, ran the following in the project root.

```zsh
"$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3.12" -m venv .venv
.venv/bin/python -m pip --version
.venv/bin/python -m pip --isolated install --no-cache-dir --only-binary=:all: --index-url https://pypi.org/simple torch numpy psutil sounddevice pytest
.venv/bin/python -m pip check
.venv/bin/python -m pip freeze --all > requirements-macos-arm64.txt
```

No broken dependencies. Direct names in requirements.txt. No system installs, model or dataset downloads, recording, playback, training or inference.

## 2026-12-22 UTC · Implementation and integration

- Added v2v diagnostics, compute and audio benchmarks, metrics, report metadata and tests. Sandbox blocked sysctl and hid devices. PyTorch stopped during import with “bad err=11 in Xbyak::Error”. Retried with native hardware access and no setting changes. Initial suite passed 26 tests. Kept pre-integration outputs under ignored reports/local/pre-integration/.
- Confirmed the GitHub destination and branch with the owner. Fetched origin, inspected commits 62b3c99 and ab77f33 and their files. The local branch had no commits. Used git merge --ff-only origin/main to adopt existing history. Preserved the old Windows benchmark, scripted replay, streaming helpers and seven tests unchanged. Merged ignore rules, kept private material local and created sanitized project memory, setup and roadmap documents.
- Added independent verification via standard-library statistics and a tamper test. Ran pip check and the [review commands](reports/phase-1/README.md#reproduce-and-challenge) with native hardware access. At 19:17 UTC, 34 tests passed, 0 failed, 0 skipped. Diagnostics, quick and full runs passed. All three JSON files passed verification. At 1024 CPU and MPS p50 were 1.222 and 0.799 ms. Offline RTF was 0.0002934 at 48 kHz and 0.0002277 at 16 kHz. No timed drops.
- Next step is independent review of phase-1/mac-baseline. Reproduce from README.md, compare raw samples and numerical checks, and record findings independently. No known local benchmark blocker in a native terminal. Await review and owner approval before any Phase 2 data work.
