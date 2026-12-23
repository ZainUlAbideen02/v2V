# V2V morning handoff · 2026-12-23 UTC

```zsh
.venv/bin/python -m v2v.app
```

Open the printed loopback address and click **Run local demo**. Stop the server with **Ctrl-C**. For a terminal-only replay use

```zsh
.venv/bin/python -m v2v.cascade --source vi --target en
```

Run from this repository root on the project Mac. No installation needed. The app lists available development recordings by language and accepts listening language names or exact codes. For example, Vietnamese to English produced real tentative captions and private PCM. All playback is disabled. Apply changes after editing. To try a room, create one, open another tab at the same address and enter the room code there. Each tab receives the other participant's replays. Use Clear or Leave after testing.

The local branch is phase-12/validation. Implementation tip de5da403732d0e248a0f71a51692dc97a281af07 precedes this documentation commit. Use `git rev-parse HEAD` for the handoff revision. No pushes. Review cleared silent experiments only. Nothing here authorizes live or public use.

## What changed

- [6 · Cascade](phase-6/README.md) and [paired scores](phase-8/paired.json) cover 30 unique provisional read clips and 60 directed views per configuration. Incremental WER 58.68% and chrF2 24.64. Five empty finals in both configurations. The earlier 21 ambiguous failed requests all hit the cap when reproduced. No improved accuracy claim.
- [7 · Controller](phase-7/README.md) found 83 conflicts on 119 early releases with a four-grapheme hold. The adaptive policy released early on zero of 120 recorded histories. It remains experimental.
- [8 · Performance](phase-8/README.md) and [12 · Validation](phase-12/README.md) show 202 seconds of cumulative start delay in 417 sequential trials. The Mac clock had apparent sleep gaps. Count 30 minutes of active replay only. Independent deadlines reduced maximum start slip to 10.18 ms in a separate minute study, with five simulated submissions withheld. Two continuous stitched trials produced private PCM around five seconds, before the stream ended. No semantic clearance.
- [9 · Duplex](phase-9/README.md), [10 · Browser](phase-10/README.md) and [11 · Shared rooms](phase-11/README.md) demonstrate real two-way and four-client replay. Three listeners got matching final captions in the shared and isolated trials. Two active source slots. One hundred listeners were simulated.

## Independent review

```zsh
git status -sb
git log -9 --format='%H %s'
.venv/bin/python -m pip check
.venv/bin/python -m v2v.evaluation verify
.venv/bin/python -m v2v.evaluation audit
.venv/bin/python -m v2v.assets check
.venv/bin/python -m v2v.languages route vi en
.venv/bin/python -m pytest -q
.venv/bin/python -m pytest -q integrations/asr_real.py integrations/mt_real.py integrations/tts_real.py integrations/cascade_real.py
.venv/bin/python -m v2v.lab all verify
.venv/bin/python -m v2v.review
.venv/bin/python -m v2v.validate_final
```

162 ordinary tests and seven real integrations passed. Six headless Chrome checkpoints passed after timeout retries. See the browser guide. Run the speaker certification audit separately with --certify-speakers and expect exit 1 for missing speaker IDs. Restore only owner-approved caches according to [setup](COMPONENTS.md). If a model or trace is absent, report it. Do not substitute references. For a single failing case use the private batch key with `--key` and the intended target. Historical verifiers require the measured commits and original private evidence. Do not regenerate evidence over reviewed summaries. For rollback coordinate a clean checkout of the previous local checkpoint, preserving all later branches.

Raw studies, screenshots without speech, and the failure ledger remain under ignored private/overnight/. Development recordings stay in the pinned Phase 2 cache. Holdout used only for integrity. Read speech, archive order bias, shared references and unknown speaker separation limit interpretation. Model and voice rights remain subject to [distribution review](phase-3/MODELS.md). No installs, external model downloads, device operation or public changes.

## Acceptance

| Check | Result and evidence |
|---|---|
| Real dev speech to PCM | PASS · [cascade](phase-6/README.md) and reference-isolation integration |
| Eligible early output | PARTIAL · [shadow segments](phase-12/README.md) arrived early. No safe release demonstrated |
| Finalization safety | PASS for active gate · [R2](phase-6/README.md). Legacy Policy remains unsafe and isolated |
| Independent language selection | PASS for prerecorded sources · [client](phase-10/README.md) |
| Unsupported routes | PARTIAL · [registry](COMPONENTS.md) rejects variants. Explicit pivot only in CLI. Automatic detection remains isolated |
| Revision integrity | PARTIAL · [private simulation](phase-7/README.md). No physical output |
| Policy comparison | PASS for replay and synthetic training only · [study](phase-7/README.md) |
| Sustained measurement | PASS for active intervals · [timings](phase-12/README.md). Sustained low-delay goal FAIL |
| Bidirectional exchange | PASS for prerecorded inputs · [duplex](phase-9/README.md) |
| Browser | PASS for tested Chrome flows · [checks](phase-10/README.md) |
| Multilingual routing | PASS for four clients · [rooms](phase-11/README.md) |
| Slow peers and revocation | PARTIAL · [room tests](phase-11/README.md). Snapshot polling, no independent physical playback queues |
| Local privacy | PASS for checked paths and workflows · ignored evidence, no upload |
| Regression and verification | PASS for recorded checks above. Human and live tests NOT RUN |
| Recovery and shutdown | PASS · clean local checkpoints, app stopped and port closure verified |
| Remaining dependencies | BLOCKED for live audio, speaker identity and [human listening](phase-12/LISTENING.md) pending explicit approval |

## Next decision

R1 remains recognition instability. R2 remains unsafe linguistic commitment. R3 covers capped decoding. R4 covers scheduling and output duration. Prioritize R2. Have fluent reviewers label minimum safe boundaries and forbidden reversals on independent original material. Compare the conservative gate against that protocol before permitting any output. No suitable direct speech checkpoint, real controller training data, verified accelerator comparison, hard native worker termination, WebRTC or acoustic echo testing. The trained toy model cannot resolve these gaps.
