# Decisions

## Phase 1

- **Execution and collaboration.** Run locally on the Mac to keep audio and compute under the owner's control. GitHub holds reviewed source, sanitized documentation and small evidence. Use phase branches and independent reruns. Revisit hosting only with explicit changes to the local-only constraint.
- **Compatibility.** Reuse native CPython 3.12.16 via a project venv. The available Apple 3.9.6 is outside current PyTorch guidance. The cached base may move, so retain a pinned PyPI snapshot and document the replacement procedure. No new package manager, CUDA stack or global changes.
- **Earlier work.** Base the review branch on GitHub main at ab77f33 and preserve its Windows benchmark, streaming helpers and replay. Their workload and percentile convention differ from the Mac suite. Keep public project memory sanitized and private additions in ignored local files.
- **Computation.** CPU FP32 supplies the reference. Run MPS only after verifying build, runtime and an actual operation with fallback disabled or unset. Keep first-use and warmed data separate because initialization and synchronization can dominate small cases. Reconsider device selection with real model workloads.
- **Measurement.** Use synchronized single multiplies with fixed inputs and a preallocated output. Compare final outputs against the first CPU result using absolute and relative tolerances of 0.0001 to allow FP32 accumulation differences, including values near zero. Report sampled memory and interpolated percentiles. Revisit batching, transfer costs and longer runs for pipeline measurements.
- **Audio.** Independent signals avoid conflating conversion with resampling. Keep the short tail. A bounded FIFO drops its oldest item under deliberate overload to limit delay. For real speech, measure lost meaning before adopting a drop policy. The fast offline loop cannot demonstrate wall-clock stability.
- **Architecture.** A modular cascade exposes component errors and makes revisions observable. Direct candidates may reduce cumulative delay. Compare both before choosing per language. Prefer a simple timing policy until held-out results justify extra training or speculative synthesis.

## Phase 2 · 2026-12-22 UTC

- Select the pinned CC BY 4.0 FLEURS release for matching priority-language and control coverage. The [source audit](../reports/phase-2/SOURCES.md) records the alternatives and rights. Public bounded archive prefixes limit transfer but introduce order bias. Revisit when a larger sampling frame is authorized.
- Keep original dev/test boundaries. Shared source text IDs justify multiway alignment. Never classify a shared English source as proof of a direct Urdu–Vietnamese translation. Count repeated directional views separately from unique recordings.
- Keep audio outside speaker certification because the indexes lack reliable speaker groups. Reconsider when trustworthy metadata or a suitably licensed replacement becomes available. No speaker embeddings. Content checks cannot establish speaker identity.
- Preserve raw UTF-8 prompts and original float32 WAVs. Validate files against the pinned indexes on every offline rebuild. Keep data and record-level exclusions private. Aggregate evidence and source checksums support review without redistributing the corpus.

## Phase 3 · 2026-12-22 UTC

- Discover recognition inputs, directed translations and voice outputs separately. Keep a general multilingual product with independent source and listening selection. No required pair, market or pivot. Same-language requests bypass translation. Fail visibly on an unsupported exact tag.
- Use CPU Whisper Tiny with prefix replay as an inexpensive multilingual reference. Keep auto detection separate from forced language. Revisit model size and native streaming after accuracy and backlog review. Use dev data only under the provisional speech scope. Repeated prefixes cannot guarantee semantic stability.

## Phase 4 · 2026-12-22 UTC

Compare whole, direct incremental and explicitly pivoted M2M100 requests on identical inputs. Score replayed ASR separately. Preserve original content and committed spans. Compare a four-grapheme hold with conservative clause agreement. Retain a failed punctuation experiment separately. Do not trade an audible conflict for a better first-commit number. Seek qualified language review before trusting any policy.

## Phase 5 · 2026-12-22 UTC

Use the installed eSpeak NG formant engine for local phrase requests and native PCM callbacks. Require the exact selected profile, dictionary and verified wheel data. Preserve each upstream commit as a whole. Compare individual and paired phrases. Use an explicitly paced silent sink on a minute exercise and a virtual drain for bulk replay. Keep generated audio private. A bounded audio queue can still leave source text waiting. Evaluate scheduling, pronunciation and safety before any integration or distribution.

## 2026-12-22 UTC · Silent research
Preserve measured modules for historical reproduction. Wrap recognition to retract contradictory tentative stability. Isolate the old policy as a historical test. No model hypothesis can authorize live delivery. Prefer bounded local replay and explicit cancellation over accumulated work.

## 2026-12-23 UTC · Validation

Use actual monotonic active replay time for the long study. Wall clock gaps consistent with sleep make it unsuitable for claiming continuous uptime. Keep the sequential baseline and compare separate deadlines for capture. Report virtual listener debt apart from capture drift. Keep all synthetic and real rendering private, with semantic delivery denied. Do not change the historical module pins to make old verification pass. Verify prior checkpoints directly from Git objects.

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

## 2026-12-23 UTC · Phase 18

- Keep Tiny as the lower-compute default. Small, quiet detection and cap retry remain explicit. Never fetch, substitute or mutate a participant’s loaded model on a profile change.
- Separate a stable clause request from the whole provisional caption. Preserve critical-cue, unknown-language and revision deferrals at finality. Retain the noneligible full final probe for diagnostic compatibility when no prior span exists. Withhold long decoder loops, and never send any model PCM to a participant.
- Measure against source frame deadlines. Raising the capture bound from three to eight seconds preserved inputs under concurrent Small decoding but increased visible delay. Keep busy and failed inputs in the denominator. A lower median among survivors cannot clear reliability.
- Keep the HTTP generated-media test and local AudioData decoding separate from in-process inference. No external discovery, active device grants or human certification. [Phase 18](../reports/phase-18/README.md).

## 2026-12-23 UTC · Phase 18 microphone fix

User requested local microphone translation and spoken output. Keep personal phrase translation separate from the prerecorded room harness. Use Small and automatic pause detection. Require an explicit browser action for capture. Keep unattended tests on generated speech and muted output.

## 2026-12-23 UTC · Consecutive microphone phrases

Keep recognition local. No downloadable local Canto-2 model was verified. Queue up to two additional phrases while the local server is processing. Defer readback when a follow-up has started. Pause capture for playback and 250 ms after it to reduce echo. Stop and warn on overflow.

## 2026-12-23 UTC · Context remains experimental

Keep the existing microphone decoder. The [paired study](../reports/phase-18/vocabulary.md) found more word edits with broad hints. Evaluate term recovery alongside false substitutions, full-transcript errors, latency and downstream meaning before promotion.

## 2026-12-23 UTC · Check meaning

Use returned PCM in a stateless loopback request. Keep the phrase slot independent and let a check yield to translation. Cap voice checks at 25 seconds and fall back explicitly to written text. Keep the last result in its originating tab on Stop. Expose manual copy and a plain external link only. Never treat a round trip as a correctness score.

Keep Small greedy recognition. Beam two was slower with uneven effects across languages. Prior recognition as context increased missed terms in a small generated comparison. Expose exact same-language recognition separately from translation inventory. See [Phase 18 findings](../reports/phase-18/check-meaning.md).

## 2026-12-23 UTC · Preserve quiet words before recognition

Keep Small greedy, one normal pass and verification on request. Preserve normal pre-roll alignment while waiting for evidence of quieter speech. A 20 ms shift hurt recognition during development. Use limited gain for sustained soft passages beside loud speech. Avoid splitting an active word at exactly 12 seconds. The 15-second server limit remains.

Treat numeric, time, currency, name and negation comparisons as tentative. Never correct a transcript from its expected translation. A separate written-text diagnostic is restricted to tests. See [measurements and limitations](../reports/phase-18/quiet-capture.md).

## 2026-12-26 UTC · Phase 18 forward recognition

Retain quiet capture, existing gain and Small greedy. [Fixing leading digital silence at 200 ms](../reports/phase-18/recognition-quality.md) increased development and reserved word errors. Keep that transform in the offline study only.

The installed decoder stops at 160 generated IDs for a configured limit of 320 and strips the end token. Allow one extra ID in a single forward call to distinguish a complete 160-token result from overflow. Ask for a repeat on overflow or malformed text. Preserve replay and the separate generated-voice check. Validate the effective limit again before changing backends.

## 2026-12-27 UTC · Phase 18 readback

Keep eSpeak NG as the default. Make each regional compact voice an explicit launch choice. [Matched generated speech](../reports/phase-18/natural-voice.md) yielded fewer recognition errors overall with macOS, higher latency and some regressions. Require listening review before promotion. Preserve target text and check the returned samples on demand. Use one request-local completion guard for both microphone and generated speech, without modifying historical model adapters.

## 2026-12-27 UTC · Phase 18 voice research

Prioritize separate recognition and voice comparisons. Preserve exact language selection and existing defaults pending matched evaluation. Use listener judgments alongside automatic checks. The [neural shortlist](../reports/phase-18/voice-research.md) records untested candidates and distribution questions. No model adoption or release approval.

## 2026-12-27 UTC · Phase 18 neural candidates

Keep neural readback behind explicit per-target bindings. The [matched pilot](../reports/phase-18/neural-upgrade.md) reduced generated-speech word edits in six languages, but Hindi cue flags increased and warm browser p95 missed the proposed allowance. Never silently switch speakers on failure. Keep pronunciation experiments outside the app. Require fluent review before promotion and resolve QnVoice speaker rights before any commercial use.

Evaluate forward Turbo separately from the fixed Small generated-voice checker. Use the installed CTranslate2 Metal runtime with its own tokenizer, 128-band features and measured token guard. Preserve the existing direct translator. Both IndicTrans2 directions require separate access.

## 2026-12-27 UTC · Repository layout

Keep the microphone launch and folder map in the [README](../README.md). Store project history here and measured evidence under [reports](../reports/). Preserve the existing model, data and journal paths so earlier checks can run at their recorded revisions. The Windows benchmark and scripted replay live in `legacy/`.

Default pytest discovery starts in `tests/` to avoid collecting third-party runtime tests. Run model and browser checks explicitly. Keep dependency pins together and include them in future source digests.

## 2026-12-27 UTC · Git attribution and historical verification

The owner authorized a one-time replacement of main and four Phase 18 branch histories using explicit leases. Keep the normal no-force-push rule. Use the corrected snapshots with identical file trees for historical checks. Six journal references require temporary aliases inside an isolated Git directory while the original verifier runs. Preserve journal bytes and all digest checks. Other clones should fetch the corrected branches and reapply any unpublished work separately to avoid restoring obsolete history.

## 2026-12-27 UTC · Phase 18 quality sprint

Keep Small and eSpeak as defaults. Turbo improved reused read speech but worsened short generated Urdu and added latency. Wider translation search introduced a blank. Preserve direct greedy decoding and only retry otherwise rejected loops with a bounded, spelling-checked clause pass. Keep selected neural voices opt-in. Five ONNX threads and the CPU arena reduced warm inference time on this Mac. The delay gap and missing human judgments still block promotion. See the [quality report](../reports/phase-18/quality-sprint.md).

## 2026-12-30 UTC · Phase 19 speech checks

Keep production defaults unchanged. Withhold readback for detected meaning conflicts and ask for a repeat on low-scoring Turbo input. Limit extra translation work to short negated quantities where a direct return route exists. Count these outcomes separately from spoken successes. Keep the existing translator while evaluating potential replacements. See [study limits](../reports/phase-19/README.md).

## 2026-12-30 UTC · Translation model selection

Keep M2M100 as the default and reverse translator. Trial the verified MADLAD-400 3B INT8 conversion for exact microphone directions with `--madlad-for`. The six preview directions improved on two small short-text panels. Longer English-to-Urdu text regressed and all candidate direction medians were slower. Keep speech recognition and voice selection independent. See the [model comparison](../reports/phase-19/madlad.md).

## 2026-12-30 UTC · Urdu recognition fallback

Keep Turbo as the selected recognizer for its normal Urdu path. When Turbo rejects a low-confidence completion, run the already-loaded Small model once for Urdu. Use its transcript when it returns one, label the response `small-fallback`, and retain the repeat request when both fail. This preserves normal Turbo latency and avoids speaking an empty or low-confidence result. See the [recognition evidence](../reports/phase-19/urdu-recognition.md).

## 2026-12-30 UTC · Urdu data and fine-tuning gate

Use the CC0 Common Voice Urdu subset for the first consented-data experiment,
with speaker-disjoint train and held-out partitions. The one-epoch Whisper Small
experiment improved unseen-speaker WER and CER, but keep the checkpoint private
and leave application defaults unchanged until CTranslate2 conversion, live
microphone checks and a same-split Turbo comparison pass. Do not attempt speaker
identification or voice cloning from Common Voice data. See [Phase 20 evidence](../reports/phase-20/urdu-training.md).

The checkpoint now has a CTranslate2 float16 conversion and an explicit
`--urdu-model` product option. Keep it opt-in: the recorded route smoke test
passed, but no physical microphone was activated and a full same-split Turbo
comparison is still required before promotion.
