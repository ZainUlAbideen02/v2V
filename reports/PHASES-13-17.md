# Independent handoff · 2026-12-23 UTC

**Local silent research demo only.** From the repository root, use the current verified environment.

```sh
.venv/bin/python -m v2v.product
```

Open the printed loopback URL, press **Run local demo**, then Stop or Ctrl-C to shut down. No physical devices. A separate single silent real replay exits automatically with `.venv/bin/python -m v2v.model_demo --profile small`. Roll back using --profile tiny or the original `.venv/bin/python -m v2v.app`.

The local chain starts at c3908b2c4705f81e7f9729beaf6b68f120592caf. The final documentation commit follows the Phase 17 code checkpoint. No push. Coordinate checkout before editing.

|Branch|Code checkpoint|Verified work and remaining gate|
|---|---|---|
|phase-13/model-evaluation|a2c2fb07264f94e0312742ea9c3eac6e9c4f758f|[Paired dev evaluation](phase-13/README.md). No stronger MT or neural voice approval.|
|phase-14/safe-streaming|a1f777f14af38001429b7ef988d158b9eac8fbca|[Six shadow policies](phase-14/README.md). Natural utility failed.|
|phase-15/live-media|f8c6db5646c4be3a2dbe98aa9e34191cf89fbabf|[Generated two-way HTTP media](phase-15/README.md). No WebRTC or devices.|
|phase-16/latency|b9eee3b7cf91c340d3deea8c523ed2b228d3cb84|[Matched scheduler trials](phase-16/README.md). Five minutes verified, two interrupted extended attempts.|
|phase-17/product-validation|68ee89464ad02a9803e0d31aa796e4ee14e816e3|[Browser, sharing and blind kit](phase-17/README.md). Human review pending.|

## What changed

Approved [Small checkpoint only](phase-13/MODELS.md), no installs. Apple silicon CPU, no accelerator claim. Same 30 development recordings and 60 linked directions. Tiny → Small at 4 s stride reduced normalized WER 58.68 → 28.99% and CER 28.06 → 11.17%. Greedy chrF2 24.642 → 36.267, caps and empty finals 5 → 0 of 60. Tiny retry alone recovered 5/5 capped calls with chrF 25.221. Clean text 44.347. Small processing RTF 0.396 versus 0.077. Keep Tiny, greedy M2M100 and generic eSpeak defaults.

Adaptive and gated logistic each released early on 0/120 natural histories. Four-grapheme hold conflicted on 83/119 early releases. On artificial fixtures, final-only violated 1/12 assessed challenges, gated logistic 0/12 by withholding all challenges. Two scripted opportunities emitted, no human judgments. Do not connect these policies to playback.

Serial → deadline → faster voice median private playable times were 16.170 → 5.154 → 5.330 seconds. Median simulated debt was 403 → 1390 → 800 ms, with 0 → 5 → 5 deferrals per 16. None below 3 s. Earlier 417-repeat results used different conditions. The 79-job sustained window deferred 26. No complete 15 or 30 minute candidate window. Restart only from zero using the Phase 16 commands.

Generated browser streams crossed in both directions, 4800 decoded samples each, one planned gap per track. Isolated translated replay reassembled 116066 samples exactly. No participant received speech. Two active sources, four-client sharing and 100 simulated listeners are separate experiments. Local tag inventory 99/100/138 for ASR/MT/voice. Only three replay sources, six scored directions, four controlled voice languages. No human-cleared routes.

## Independent verification

```sh
.venv/bin/python -m pip check
.venv/bin/python -m v2v.evaluation verify
.venv/bin/python -m v2v.evaluation audit
.venv/bin/python -m v2v.assets check
.venv/bin/python -m v2v.upgrade check
.venv/bin/python -m pytest -q
.venv/bin/python -m pytest -q integrations/asr_real.py integrations/mt_real.py integrations/tts_real.py integrations/cascade_real.py
.venv/bin/python -m v2v.lab all verify
.venv/bin/python -m v2v.review
.venv/bin/python -m v2v.validate_final
.venv/bin/python -m v2v.studies 13 14 15 16 17
.venv/bin/python -m v2v.check_matched
export NODE_PATH="$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules"
export PATH="${NODE_PATH%/*}/bin:$PATH"
.venv/bin/python integrations/local_browser.py media
.venv/bin/python integrations/local_browser.py release
```

Baseline 162 ordinary and 7 real passed. Final 181 ordinary and 7 real passed without skips after resolving local draft test name collisions. Two earlier UI timeouts followed by two complete passes and port closure. Historical verification is read-only. New runs use private/phase-13-17 and reports/phase-N/summary.json. Match meta.utc to the private JSON. Re-run each linked protocol for fresh results. Reverification checks retained records and current source digests, not independent quality or human validation. No official test rows used for model development.

**Next decision.** Seek independent bilingual annotation approval for the 120 histories. Mark earliest safe units, late corrections, forbidden assertions and uncertainty blind to policy. Replay all six policies with `.venv/bin/python -m v2v.shadow` and compare assessed early coverage, conflicts and critical violations before considering nomination. Natural training requires a separate rights-cleared corpus. Physical tests require reviewed device controls, owner authorization and participant consent per purpose. Runtime, model, dataset and voice redistribution review remains open. No release, recruitment or live authorization.
