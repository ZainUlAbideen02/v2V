# Progress

## 2026-12-30 UTC · Phase 27 real candidates and focused frontend

Connected the real local M2M100 and optional MADLAD candidates behind the quality
pipeline, added engine provenance and a local text retranslation endpoint, and
improved the frontend with editing, correction capture, copy and export. Full
suite: 458 passed. See [Phase 27 evidence](../reports/phase-27/frontend-and-candidate-bakeoff.md).

## 2026-12-30 UTC · Phase 26 quality pipeline architecture

Added the model-agnostic quality pipeline with candidate provenance, conservative
normalization, glossary scoring and safety decisions for risky output. It is
available to microphone mode through the explicit `--quality-pipeline` flag and
does not change the historical default. Full suite: 458 passed. See [Phase 26
evidence](../reports/phase-26/quality-pipeline.md).

## 2026-12-30 UTC · Phase 25 Urdu quality upgrade

Built the larger quality workflow: a private 1,000-row bilingual reviewer queue,
manifest validation, a two-way model promotion gate, and a consent-first
12-hour/24-speaker Urdu speech collection plan. The queue currently has 20
diagnostic rows and 980 unfilled slots; no model was promoted. See [Phase 25
evidence](../reports/phase-25/urdu-quality-upgrade.md).

## 2026-12-30 UTC · Phase 24 bilingual evaluation scaffold

Started a bounded English↔Urdu quality milestone. Added a private manifest
builder and evaluator with explicit human-review status, critical-category tags,
and a 500-row/two-reviewer promotion gate. The initial local diagnostic contains
20 rows (10 per direction) and is not evidence for model promotion. M2M100
remains the default. See [Phase 24 evidence](../reports/phase-24/bilingual-evaluation.md).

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
- Added independent verification via standard-library statistics and a tamper test. Ran pip check and the [review commands](../reports/phase-1/README.md#reproduce-and-challenge) with native hardware access. At 19:17 UTC, 34 tests passed, 0 failed, 0 skipped. Diagnostics, quick and full runs passed. All three JSON files passed verification. At 1024 CPU and MPS p50 were 1.222 and 0.799 ms. Offline RTF was 0.0002934 at 48 kHz and 0.0002277 at 16 kHz. No timed drops.
- Next step is independent review of phase-1/mac-baseline. Reproduce from README.md, compare raw samples and numerical checks, and record findings independently. No known local benchmark blocker in a native terminal. Await review and owner approval before any Phase 2 data work.

## 2026-12-22 UTC · Independent clearance and Phase 2

- The reviewer accepted Phase 1 at 407dce5a6b8ff6ab1e7d80a5bcef67411c52ce83. Read the local review addendum, ran pip check and passed all 34 tests. Before editing source, ran `.venv/bin/python -m v2v.verify reports/phase-1/20*.json reports/local/review-407dce5/20*.json` at that revision. All six passed. Original and independent findings remain unchanged. Later files change the source digest.
- Started phase-2/evaluation-data at the accepted commit. No existing local dataset. Verified ignored roots, audited four sources and selected public FLEURS. Used existing Python and NumPy. No additional installs, microphone, models, training or inference. Added acquire.py, corpus.py, evaluation.py, asset hashes, tests and the [review package](../reports/phase-2/README.md).
- The first Common Voice metadata link returned 404. Located its scripted-speech release index instead. Archive sizes ruled it out for this budget. FLEURS acquisition used six indexes and six 20 MiB ranges. All payloads including discovery totaled 128,327,175 bytes. Confirmed cache reuse. An interrupted-read test initially used a wrapper without HTTP headers. Corrected the mock and reran the whole suite.
- Ran the [exact reproduction sequence](../reports/phase-2/README.md#reproduction). 72 passed, 0 failed, 0 skipped. Two offline builds matched byte for byte. Verified 60 clips totaling 611.14 s, 120 parallel text and 120 linked speech translation records. No detected clip duplicates or content overlap. Speaker certification returned exit 1 as expected because reliable IDs are absent.
- Next, independently reproduce the [aggregate checks](../reports/phase-2/summary.json), review the text-only freeze proposal and resolve speaker metadata before any audio certification. No Phase 3 work without owner and reviewer clearance.

## 2026-12-22 UTC · Phase 3

Rechecked the accepted Phase 2 commit 26017e75f90b4a5f3d86d600f468738e06868776. All 72 baseline tests, pip check, manifest verification and content audit passed. Strict speaker certification returned the expected exit 1 for missing identity evidence. Preserved reviewer notes. Installed five approved project wheels and verified two model bundles. Added [component setup](../reports/COMPONENTS.md), language routing, versioned events, ASR, replay and evidence commands. Initial VAD missed quiet speech. Updated its onset gate and repeated the [full protocol](../reports/phase-3/README.md). 86 tests plus one real Whisper integration passed. Streaming partials preceded end of paced input, with substantial errors and stability conflicts. Proceed to independent MT trials with these limitations visible.

## 2026-12-22 UTC · Phase 4

Resumed phase-4/incremental-mt from the previous session at 2774aaf. Preserved the private quick and full runs and verified the ASR source files against the Phase 3 commit. Rechecked pip, assets, the manifest, audit and expected speaker rejection. Native Mac tests passed after restricted PyTorch import failed. Added timing, provenance and pivot checks, reviewed private failed calls, and generated the [translation report](../reports/phase-4/README.md) with 307 records. Main gates never released early on the pilot. Retained the failed boundary experiment. No publication. Proceed to independent, silent synthesis only.

## 2026-12-22 UTC · Phase 5

Created phase-5/streaming-tts from 52ef5aa. Reused the approved wheel. Verified engine and data hashes, exact profile selection and PCM callbacks. Three profiles loaded despite missing dictionaries. Excluded those routes explicitly. Added generation checks and shutdown handling after the first run and preserved the earlier private traces. The [final protocol](../reports/phase-5/README.md) verified 125 files and the separate quick report. Both paced runs exposed about 8.5 seconds of text scheduling delay. Added a fresh-run option for the MT diagnostic to avoid a circular dependency on an existing summary. All three component reports verified offline. Native suite passed 128 ordinary and four opt-in integration tests. No microphone, speaker, system changes or new installations. Stop for review before Phase 6.

## 2026-12-22 UTC · Phase 6

Connect causal local replay and deny live delivery. See [commands and gaps](../reports/phase-6/README.md).

## 2026-12-22 UTC · Phase 7

Compare five shadow timing policies and synthetic logistic baseline. See [commands and gaps](../reports/phase-7/README.md).

## 2026-12-22 UTC · Phase 8

Measure paired quality and expose real replay scheduling drift. See [commands and gaps](../reports/phase-8/README.md).

## 2026-12-22 UTC · Phase 9

Exercise two real concurrent directions over loopback. See [commands and gaps](../reports/phase-9/README.md).

## 2026-12-22 UTC · Phase 10

Launch a local silent browser client with real captions. See [commands and gaps](../reports/phase-10/README.md).

## 2026-12-22 UTC · Phase 11

Validate shared fan-out with four clients and simulated listeners. See [commands and gaps](../reports/phase-11/README.md).

## 2026-12-23 UTC · Phase 12

Completed 417 paced repetitions in 1803.96 monotonic seconds with wall clock gaps. Confirmed substantial upstream delay. A second scheduler bounded start delay on 16 trials and deferred five virtual submissions. Preserved the 21 cap failures. Added 48 kHz propagation, mixed-subscription handling, disabled consent boundary and continuous private rendering. The [validation report](../reports/phase-12/README.md) records the experiments, failures and limits. Final regression suite passed 162 ordinary tests and seven real integrations. Browser timeout recurred before increasing the test budget and requiring explicit playable text. Final browser run passed, with port shutdown verified. No live or human approval.

### Phase 13 · 2026-12-23 UTC · Paired model evaluation

Small improves development recognition at higher cost. Keep Tiny and greedy defaults. See [evidence](../reports/phase-13/README.md). Live delivery and publication remain closed.

### Phase 14 · 2026-12-23 UTC · Causal shadow comparison

The experimental policy defers all natural histories. Keep it isolated. See [evidence](../reports/phase-14/README.md). Live delivery and publication remain closed.

### Phase 15 · 2026-12-23 UTC · Isolated two-way generated media

Use exact synthetic packets on loopback. Physical devices remain unavailable. See [evidence](../reports/phase-15/README.md). Live delivery and publication remain closed.

### Phase 16 · 2026-12-23 UTC · Clocked scheduler comparison

Deadline scheduling reduced start drift. Audio debt and sleep interruptions prevent promotion. See [evidence](../reports/phase-16/README.md). Live delivery and publication remain closed.

### Phase 17 · 2026-12-23 UTC · Validate the local silent research app

Launch with .venv/bin/python -m v2v.product. The local silent demo passed 181 tests and seven real integrations. Coordinate checkout handoff before edits. See [evidence](../reports/phase-17/README.md). Live delivery and publication remain closed.

## 2026-12-23 UTC · Phase 18 partial, ready for independent review

Started at reviewed 42584a6. Passed the pre-edit 181 ordinary and seven real checks. Reproduced the four punctuation failures and the historical 120/120 deferrals. Added a separate multilingual controller, immutable private receiver, model choices, bounded quiet input and cap retry, causal room rehearsal, assessment materials and clocked stress. Preserved earlier reports, failed attempts and reviewer notes.

Final implementation 839f03152a4618804fbd0e5e3bf7c00aecf1904c passed `.venv/bin/python -m v2v.verify_conversation` with 244 ordinary and seven real tests, historical checks, 17 journal checks, three browser suites and six fresh directed views. An older browser harness initially found a hidden disclosure and then detached button binding errors. Both were corrected before the successful rerun. No physical devices or installations. The reciprocal generated timing result conflicted later. No verified early development output. One and five minutes completed, but the stressed workload remained unstable after retry. Longer trials await a stable workload. See [Phase 18 evidence](../reports/phase-18/README.md). Maintain closed live and publication gates.

## 2026-12-23 UTC · Phase 18 microphone fix

Fixed the repeated demo response by making the default product use browser microphone input. Added local phrase translation and optional speech. The old room tests explicitly request --replay. See [tests and limits](../reports/phase-18/microphone.md).

## 2026-12-23 UTC · Consecutive microphone phrases

Reproduced missed follow-up speech in muted Chrome with two generated phrases one second apart and the first request delayed 1.5 seconds. The old page timed out waiting for both outputs. The updated page returned both in order. All six microphone unit checks passed.

## 2026-12-23 UTC · Local vocabulary experiment

Implemented a separate Whisper prompt adapter and paired [vocabulary study](../reports/phase-18/vocabulary.md). Ran 260 tests, a 16-sentence synthetic study and 30 real dev controls. Unconditional hints caused an incorrect name substitution. The guarded variant matched baseline on generated audio. No microphone behavior change.

## 2026-12-23 UTC · Phase 18 Check meaning

Started on a clean 406dc3e with 260 passing tests. Added an on-demand generated-voice check, explicit text fallback and manual comparison to the microphone page. Checked installed coverage and 15 extra transcription-only choices. Measured beam two and short context without changing the default. Optimized browser PCM preparation. See [results, limitations and exact commands](../reports/phase-18/check-meaning.md).

Passed dependency checks, 278 ordinary tests, 12 real integrations, the muted Chrome microphone suite and historical verification of 17 journals. Local only. Independent review pending.

## 2026-12-23 UTC · Phase 18 quiet capture and meaning cues

Reproduced the independent review on a194c19 before editing. Fixed soft onset and tail loss, corrected a pre-roll regression and added bounded gain for mixed-volume speech. Added matched Chrome capture tests, decimal and polarity regressions, and an isolated written versus voice diagnostic. [Results, commands and limits](../reports/phase-18/quiet-capture.md).

All 25 generated phrases at each level reached recognition and translation in the paired browser test. Critical warnings remain heuristic. Direct server development scores held at 27.81% WER and 36.98 chrF2. Passed 301 ordinary tests, 13 real integrations, muted Chrome, dependency checks and historical verification. Local review pending. No push or device use.

## 2026-12-26 UTC · Phase 18 recognition quality

Reproduced the reviewer's 188/676 word edits on clean `608bab1`. Stabilizing exact leading silence at 200 ms increased edits to 191 on development speech and from 82 to 87 on the separate 144-word generated panel. Kept the existing quiet capture and single Small greedy pass. Confirmed a Vietnamese to Urdu translation was withheld for repetition after a name substitution.

Added a microphone-only check for decoder overflow and malformed UTF-8. The final reviewer probe still measured 27.81% WER. Passed dependency checks, 315 ordinary tests, 14 real integrations, muted Chrome, all historical capture groups and verification of 17 journals. [Matched results and exact commands](../reports/phase-18/recognition-quality.md). Local handoff only. Independent review pending.

## 2026-12-27 UTC · Phase 18 local voice review

Started from verified main at `dfc6890`. Reproduced the simulated Check meaning prefix failure and shared the one-pass completion guard. Added opt-in macOS readback with explicit locale bindings. [Measurements and exact commands](../reports/phase-18/natural-voice.md) cover 14 matched multilingual scripts and nine browser pairs. Fewer word edits overall, higher synthesis and browser latency. Human listening pending.

Dependency checks, 339 ordinary tests, 14 model integrations, one additional real Mac cancellation and restart test, both muted Chrome runs and 17 historical journals passed. The private player loaded all 28 clips paused. No physical devices, software installation or model downloads. No main merge or release.

## 2026-12-27 UTC · Phase 18 independent voice review

Reproduced 71 versus 34 word edits in 14 generated pairs on 8caaca2. Passed 339 ordinary tests, 15 real integrations, native muted Chrome and 17 journal checks. Added aggregate-only paired direction and same-text diagnostics. The Urdu readback gap persisted with translation bypassed. [Evidence, sources and commands](../reports/phase-18/voice-research.md). No model installation, device use or changes to product defaults.

## 2026-12-27 UTC · Phase 18 neural upgrade trial

Branched `phase-18/neural-upgrade` from `6ab943e`. With owner approval for both groups, installed isolated ONNX Runtime 1.32.0 and pinned QnVoice Urdu Matcha, KittenTTS 2 Mini INT8 and faster-whisper-large-v3-turbo (CTranslate2 MPS). Both IndicTrans2 checkpoints remained gated and untouched. Kept Small, M2M100 and eSpeak NG as defaults behind opt-in `--neural-voice` and `--turbo-for` flags.

Matched generated-speech panel reduced word edits across all six languages (`327 → 166` of `549`), with Hindi cue flags rising (`2 → 4`) and muted Chrome warm p95 adding ~1.0 s (over the proposed 300 ms allowance). Same-text controls cut Urdu edits from `159 → 63` of `186` and English from `17 → 5` of `217`. Forward Turbo on Metal cut combined dev word edits from `188 → 109` of `676` (`ur → en` chrF2 `31.13 → 41.04`, `ur → vi` `27.64 → 35.59`), while regressing on small synthetic eSpeak Urdu fixtures. Passed dependency checks, `343` unit tests, `17` real integrations, both muted Chrome suites, `17` historical journals and live preview checks on `http://127.0.0.1:8820`. Human listening remains pending. [Full evidence and commands](../reports/phase-18/neural-upgrade.md).

## 2026-12-27 UTC · Independent neural review and repository cleanup

Reviewed `8d3e918`. Moved project notes, pinned environments, legacy scripts and their tests into dedicated folders. The [README](../README.md) now separates normal microphone use from optional previews and replay. The application, model files and historical measurements are unchanged.

The default unit run now covers the previous 343 tests, seven earlier replay and streaming tests and a new check for dependency pins. All 351 passed. The 17 real integrations passed and the historical checks verified Phase 17 and 17 Phase 18 journals. See [review details](../reports/phase-18/neural-upgrade.md#independent-review-and-reproduction).

## 2026-12-27 UTC · History repair

Verified matching file trees across all 82 prior commits. The corrected cleanup snapshot includes the complete project and supersedes the conflicting older main. Retargeted historical source lookups to equivalent commits without changing measurements. Passed 351 tests and the Phase 6–11 review. A single-branch clone without the obsolete commits passed Phase 17 verification and all 17 Phase 18 journals.

## 2026-12-27 UTC · Phase 18 quality sprint

Verified the combined Turbo and voice preview in muted Chrome with generated media. The corrected browser run decoded 28/28 requested buffers. Added route and failure tests, shared microphone route validation and bounded recovery of rejected translation loops. The 373 unit tests and 17 real integrations passed. Faster neural rendering still misses the latency goal. Prepared 120 private blind comparisons across six languages. Listener and bilingual reviews remain pending. See the [quality sprint results](../reports/phase-18/quality-sprint.md).

## 2026-12-28 UTC · Quality handoff

The final paired run reproduced the development scores. The new recovery removed the generated English Turbo blank. Rechecked the eight selected voice labels, Urdu and Spanish audio and reverse results on the loopback preview. Ready for independent review.

## 2026-12-30 UTC · Phase 19 local preview

Added checks for unreliable Turbo output, translation discrepancies and unsafe loop retries. Exposed warnings through the existing interface. Tested muted generated input and verified both historical checkpoints. The optional preview adds German Turbo. Conversational accuracy and human preference remain unverified. See [evidence and reproduction](../reports/phase-19/README.md).

## 2026-12-30 UTC · Local MADLAD trial

Verified four approved files in ignored storage and reused the installed runtime. Added explicit per-direction selection, checked 150 paired text translations and tested the local browser path with generated input. The [report](../reports/phase-19/madlad.md) separates clean-text evidence, speech limitations and timing. Keep the control and comparison previews separate.

## 2026-12-30 UTC · Urdu recognition fallback

Added a low-confidence Turbo fallback to the existing Small recognizer for Urdu. The normal Turbo path is unchanged. Focused tests, the full 444-test suite and the muted Turbo browser flow passed. The fallback improves selected generated low-confidence cases, while fresh human Urdu recordings remain unmeasured. See [recognition evidence](../reports/phase-19/urdu-recognition.md).

## 2026-12-30 UTC · Phase 20 Urdu speaker-disjoint training

Downloaded 10.08 hours of CC0 Common Voice Urdu audio (8,612 clips), preserving
80 training speakers and 27 unseen held-out speakers. One full MPS epoch of
multilingual Whisper Small fine-tuning reduced held-out WER from 44.97% to
36.74% and CER from 18.03% to 13.40% on all 1,290 held-out clips. The checkpoint
is private and not connected to product defaults. Conversion, live microphone
testing and Turbo comparison remain pending. See [training evidence](../reports/phase-20/urdu-training.md).

Converted the checkpoint to CTranslate2 float16 and added an explicit
`--urdu-model` opt-in route. The converted model matched the Transformers check
on 100 held-out clips (WER 34.79%, CER 11.17%), and a recorded held-out clip
reached the local microphone endpoint with `recognizer: urdu-finetuned`.
Physical microphone activation remains deliberately unperformed. All 445 unit
tests passed; defaults remain unchanged. See the [updated evidence](../reports/phase-20/urdu-training.md).

## 2026-12-30 UTC · Phase 21 Urdu same-split promotion gate

Compared base Small, the Urdu-finetuned Small checkpoint and Large V3 Turbo on
the same 1,290 unseen-speaker Urdu clips. Turbo measured 31.93% WER, 13.57% CER,
1.17 s p50 and 1.41 s p95 local recognition latency, beating fine-tuned Small
WER (36.74%) but returning 72 empty outputs (5.58%). This is a conditional pass:
keep Turbo as the measured primary candidate, retain repeat/fallback behavior,
and do not change product defaults until a fine-tuned fallback is tested on
fresh consented microphone recordings. See [Phase 21 evidence](../reports/phase-21/urdu-same-split.md).

## 2026-12-30 UTC · Phase 22 English ↔ Urdu combined quality gate

Compared the installed direct M2M100 and MADLAD engines on the existing local
development panel. M2M100 measured chrF2 42.28 for English → Urdu and 44.12 for
Urdu → English; MADLAD measured 40.64 and 63.25 respectively, but was roughly
3–5× slower. Keep M2M100 as the global default. MADLAD is only a candidate for
an Urdu → English preview after a new 500-sentence bilingual human evaluation
and real microphone end-to-end check. See [Phase 22 evidence](../reports/phase-22/en-ur-combined-quality.md).

## 2026-12-30 UTC · Phase 23 Urdu fine-tuned fallback

When Turbo returns an empty Urdu transcript, the microphone route now tries the
opt-in converted Urdu checkpoint before the existing Small fallback. The normal
Turbo path and all product defaults remain unchanged. Added a regression for
fallback ordering; 446 unit tests passed. See [Phase 23 evidence](../reports/phase-23/urdu-finetuned-fallback.md).
