# Independent component review · 2026-12-22 UTC

All three components have local execution evidence and await independent review. No live cascade, playback or end-to-end measurement. Phase 6 remains on hold. Each participant independently selects source and listening language. Exact tags, explicit MT directions and the requested voice must be available. There is no required pivot.

| Stage | Local evidence | Open issue |
|---|---|---|
| [Recognition](phase-3/README.md) | 30 provisional dev clips, 125 trials, en / ur / vi. 35 partials before the paced endpoint. | 17 paced stability conflicts and high error rates. |
| [Translation](phase-4/README.md) | 307 records. All six ordered pilot directions, 60 clean rows and 60 linked replays. | No early primary releases on clean rows. Five empty replay finals. One unsafe experimental conflict. |
| [Synthesis](phase-5/README.md) | en / ur / vi / es, 115 recorded translation commits and a paced minute exercise. | Simulated playout only. Backpressure delayed input. Human quality unknown. |

The holdout remains untouched by model work. The Phase 2 reader verifies the frozen snapshot, including test data, only for integrity. No reliable speaker IDs. The pilot establishes neither conversational suitability nor universal language coverage.

## Environment and discovery

From a new terminal at the repository root use the existing .venv. For a new environment follow the pinned baseline in the [setup guide](../docs/setup.md) first. Add only approved component dependencies. All new wheels were installed from PyPI into the project venv. Keep the original Phase 1 snapshot unchanged.

```zsh
.venv/bin/python -m pip --isolated install --no-cache-dir --only-binary=:all: --index-url https://pypi.org/simple -r requirements/components.txt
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

[Phase 5 synthesis](phase-5/README.md) · [results](phase-5/RESULTS.md). The voice inventory reports missing dictionaries separately. Demo options are restricted to original fixtures.

## Review sequence

On this Mac, with the verified cache and private traces, run the following at the root. Use the equivalent phase branch for historical source checks. The 128 ordinary tests include 72 from Phase 2, 14 added for ASR, 17 for MT and 25 for TTS. Four opt-in integrations exercise actual engines. No skips or failures in the final run.

```zsh
.venv/bin/python -m pip check
.venv/bin/python -m v2v.evaluation verify
.venv/bin/python -m v2v.evaluation audit
.venv/bin/python -m v2v.assets check
.venv/bin/python -m pytest -q
.venv/bin/python -m pytest -q integrations/asr_real.py integrations/mt_real.py integrations/tts_real.py
.venv/bin/python -m v2v.lab all verify
.venv/bin/python -m v2v.lab all quick
.venv/bin/python -m v2v.lab all full
```

Separately run `.venv/bin/python -m v2v.evaluation audit --certify-speakers`. Expect exit 1 specifically for missing speaker evidence. The benchmark commands execute the components sequentially. Each uses its own inputs and the previously recorded upstream run, so repeating the suite cannot silently change a comparison. For each fresh ID run `.venv/bin/python -m v2v.lab STAGE summary --run RUN_ID` with asr, mt or tts. Verify compares the tracked evidence to its original private run. Keep all original runs.

A checkout without private traces cannot verify historical predictions. To generate replacement evidence in a separate coordinated review checkout, provision the approved caches, run ASR full and use the maintainer publish-report command to select that full ID before running MT. Regenerate the Phase 4 challenge, continuation and boundary aggregates as described in its guide. Use the new full MT ID for the diagnostic before generating its report. The following maintainer sequence updates tracked evidence locally. Replace the three ID arguments with printed full run IDs. Preserve the historical branches.

```zsh
.venv/bin/python -m v2v.lab asr full
.venv/bin/python -m v2v.lab asr publish-report --run ASR_ID
.venv/bin/python -m v2v.lab mt full
.venv/bin/python -m v2v.regressions
.venv/bin/python -m v2v.continuation
.venv/bin/python -m v2v.boundary
.venv/bin/python -m v2v.probe_mt --run MT_ID
.venv/bin/python -m v2v.lab mt publish-report --run MT_ID
.venv/bin/python -m v2v.lab tts full
.venv/bin/python -m v2v.lab tts publish-report --run TTS_ID
.venv/bin/python -m v2v.lab all verify
```

Use the existing Mac for historical verification. Never substitute references for missing predictions or upload private traces.

Historical commits are 2774aaf07eb40bea55df52004eed581c61b8a28a for ASR and 52ef5aa9ace5439cd658374ceacd13b370acdca4 for MT. Check the Phase 5 tip with `git rev-parse phase-5/streaming-tts`. Compare against `git ls-remote --heads origin` only when online. Review the risks above, reproduce component evidence, agree on a safety and listening protocol and obtain independent clearance before any Phase 6 work.
