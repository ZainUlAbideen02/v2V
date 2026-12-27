# Local setup on Apple silicon

## Base environment

Use a native arm64 CPython 3.12 with venv, Git and Xcode Command Line Tools. The tested interpreter was CPython 3.12.16. The selected torch wheel targets macOS 14+ arm64. Check [PyTorch installation guidance](https://pytorch.org/get-started/locally/), [PyPI wheel tags](https://pypi.org/project/torch/#files) and [Apple MPS guidance](https://developer.apple.com/metal/pytorch/) when changing versions.

From the project root in zsh, inspect any existing .venv before using it. With setup approval and **only if .venv is absent**, use the installed interpreter. Set PY to the path of a compatible interpreter.

```zsh
PY="$(command -v python3.12)"
"$PY" -c 'import platform; print(platform.python_version(), platform.machine())'
"$PY" -m venv .venv
.venv/bin/python -m pip --version
.venv/bin/python -m pip --isolated install --no-cache-dir --only-binary=:all: --index-url https://pypi.org/simple -r requirements/macos-arm64.txt
.venv/bin/python -m pip check
```

The version snapshot includes pip and transitive packages. The five direct dependencies are in requirements.txt. No global installation or shell activation is needed. Keep the base interpreter available for the lifetime of this venv.

## Speech and translation

The base environment alone supports the [Phase 1 benchmarks](../reports/phase-1/README.md). Follow the [component setup](../reports/COMPONENTS.md) for translation, recognition and speech. Reuse verified local assets. Review sizes and terms before approving any missing downloads.

Run `.venv/bin/python -m v2v.upgrade check` to verify [Whisper Small](../reports/phase-13/README.md). If missing and approved, use `.venv/bin/python -m v2v.upgrade fetch` to download it. The [neural preview](../reports/phase-18/neural-upgrade.md) uses a separate optional runtime.

Return to the [launch guide](../README.md) after setup.

## Historical verification

The [pilot](../reports/phase-2/README.md) describes the local development recordings and text references. See [source terms](../reports/phase-2/SOURCES.md) and [schema](../reports/phase-2/SCHEMA.md). Use development rows only for benchmarks. Verify an existing pilot with `.venv/bin/python -m v2v.evaluation verify`.

### Phase 1 benchmarks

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

## Earlier experiments

- The original scripted replay runs with `.venv/bin/python -m legacy.replay`. The benchmark in `legacy/` requires Windows.
- [Overnight experiments](../reports/OVERNIGHT.md) and [Phases 13–17](../reports/PHASES-13-17.md) cover earlier pipeline and timing work.
- Use `.venv/bin/python -m v2v.product --replay` for the [silent two-tab rehearsal](../reports/phase-18/REHEARSAL.md). The default launch now opens microphone mode.
