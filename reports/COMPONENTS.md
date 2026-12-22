# Local components

From a new terminal at the repository root use the existing .venv. For a new environment follow the pinned baseline in the [root guide](../README.md) first. Add only approved component dependencies. All new wheels were installed from PyPI into the project venv. Keep the original Phase 1 snapshot unchanged.

```zsh
.venv/bin/python -m pip --isolated install --no-cache-dir --only-binary=:all: --index-url https://pypi.org/simple -r requirements-components.txt
.venv/bin/python -m pip check
.venv/bin/python -m v2v.assets fetch --online
```

Only the last command fetches model artifacts. It is unnecessary on a verified cache. The local loaders use CTranslate2 paths, explicit tokenizers and bundled eSpeak NG data. They never run remote code or use a service. The CLI sets HF_HUB_OFFLINE and TRANSFORMERS_OFFLINE to 1 if absent. Tests and inference need no internet. See [model selection and terms](phase-3/MODELS.md). Existing FLEURS dev data must be provisioned separately per [Phase 2](phase-2/README.md).

```zsh
.venv/bin/python -m v2v.assets check
.venv/bin/python -m v2v.languages list
.venv/bin/python -m v2v.languages describe vi
.venv/bin/python -m v2v.languages route vi ur
.venv/bin/python -m v2v.languages route vi ur --pivot en
.venv/bin/python -m pytest -q
```

Routes are computed on demand. The installed asset inventory and historical exercises in reports are separate. A tag requires an exact match after case normalization. Whisper's legacy jw maps explicitly to jv. Voice metadata uses language files, excluding demographic and machine identifiers. A successful lookup indicates assets, never quality. A script or region cannot be silently replaced by a base language. An unsupported request returns nonzero. Missing assets do not trigger network requests.

## Independent stages

[Phase 3 recognition](phase-3/README.md) · [results](phase-3/RESULTS.md)

Each run uses a monotonic clock in milliseconds relative to a fresh session. Source sample positions and simulated or observed availability are distinct. The v1 event envelope includes stream, utterance, sequence, kind, source start/end and rate, language, backend configuration, revision, grapheme stability boundary, span, reason and availability. Keep raw text and prediction events under ignored private/phase-N/. Reports contain distributions and counts. A missing measure means unavailable. RSS after a run is a sample. Timings are sensitive to machine load.

The CLI writes a new private run per execution. For a new run use `.venv/bin/python -m v2v.lab asr summary --run RUN_ID` with its printed ID. The verify command checks the original local run against its source digest, aggregate JSON and generated RESULTS.md. For published evidence a different machine must reproduce a new run because private traces stay local. Only maintainers preparing new evidence should use publish-report, which updates the tracked summary and generated table. Preserve prior reports in Git.

## Troubleshooting

Check pip and asset verification first. A missing or mismatched model fails closed. Check the pinned manifest with v2v.evaluation verify. Missing local evidence requires a new independent run. For historical verification use the corresponding commit and private trace. Coordinate any checkout changes. A CPU backend warning about experimental MPS is informational. This benchmark requests CPU explicitly. No background microphone, speaker or network services are started.

[Phase 4 translation](phase-4/README.md) · [results](phase-4/RESULTS.md). Replay preserves private ASR timestamps and matches clip and alignment identity. The separate artificial continuation variant is unsafe for delivery. Every real translation remains unreviewed for semantics.
