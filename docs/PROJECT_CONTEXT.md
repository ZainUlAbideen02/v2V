# Project context

## Current app · 2026-12-30 UTC

The [microphone app](../README.md) translates phrases on one Mac. Spoken input and output are selected separately. Whisper Small, M2M100 and eSpeak NG are the defaults. [Neural voices and Turbo](../reports/phase-18/neural-upgrade.md) are separate experiments. The [MADLAD comparison](../reports/phase-19/madlad.md) optionally changes direct forward translation for explicitly selected directions. The two-client replay is a silent research tool. The goals below extend beyond the current app.

V2V is a general-purpose multilingual communication engine. Each participant selects their spoken language and preferred listening language independently. Discover installed capabilities per stage, preserve regional and script variants and expose every reliable direction. No country, pair, fixed language count or English bridge defines the product. The historical inspiration and the local three-language pilot are examples only. Require explicit pivot selection, evidence per direction and transparent unsupported results.

## What correctness means

Begin useful output during continuous speech without requiring a sentence boundary or long silence. Delay a commitment if upcoming context can reverse intent. For “Please do not open the door”, saying “open the door” early is a critical error. Evaluate names, quantities, directions, corrections, questions, accents and code-switching. Keep tentative text, approved text, queued audio and already heard words distinct. A revision cannot undo audio a listener heard.

## Proposed system

Each speaker gets a separate track with echo control, denoising, bounded frames, speech detection and language identification. Streaming ASR feeds context-aware incremental translation. A timing policy can WAIT for context, COMMIT reliable output, REVISE unplayed content or FINISH the utterance. Streaming synthesis and paced playback feed subscribers by language. Eventually share work per active speaker and target language. Protect against cross-talk, runaway queues, repeated output, feedback and interruption errors.

Compare a replaceable cascade with direct speech translation on identical samples before considering hybrid routing. Evaluate time to first meaningful audio, critical-information lag, end offset, revisions, backlog, dropouts, quality and memory separately. Linguistic waiting contributes beyond compute time. Under three seconds end to end is an initial research goal. Phase 1 cannot measure it.

## Evidence and constraints

The historical Windows plan has been superseded by local Mac execution. The [Phase 1 measurements](../reports/phase-1/README.md) establish an M1 Pro, 10 cores, 32 GiB unified memory, native arm64 Python and real MPS operations. Earlier JavaScript assertions and the repository's scripted replay only illustrate behavior under supplied hypotheses. Phase 1 evaluated no speech model or translation pipeline.

Keep execution, training, data and models local. Use GitHub for code, sanitized documentation and compact evidence. Avoid cloud processing, paid dependencies and trial-based services. Keep audio private, temporary and consented. Voice identity transfer would require explicit opt-in, withdrawal and a generic fallback. Future rooms need authentication, encrypted transport and per-listener isolation.

## Leads to verify before adoption

- Investigate Silero VAD, WebRTC audio processing, Whisper with SimulStreaming, cache-aware Conformers and RNN-T for speech. Compare direct and pivot translation using candidates such as Hy-MT, NLLB and Marian. Explore lightweight local TTS including Kokoro, MMS and Qwen.
- Revisit SeamlessStreaming, StreamSpeech, Hibiki and LIVoice-Simul for direct comparisons. Evaluate wait-k, LocalAgreement, AlignAtt, EMMA and stable-prefix training. Compare rules, boosted trees and recurrent policies using agreement, negation, ASR confidence, names and playback backlog. Speculative audio would need a discardable pre-play queue.
- Investigate FLEURS, Common Voice, CoVoST, FLORES, MuST-C and OPUS. Verify licenses, availability, language directions, split integrity, consent and provenance before use. Start small. Consider English, Urdu, Vietnamese, Arabic, Japanese, Spanish, Mandarin and German as evaluation languages.
- These are leads. Verify primary sources, versions, model cards, streaming support, language coverage, license scope and measured local cost before selecting anything. Research novelty remains open.

## Phase 2 evidence

The owner and reviewer cleared dataset preparation after Phase 1. The [multilingual pilot](../reports/phase-2/README.md) uses FLEURS read speech and shared human-written references in Urdu, Vietnamese and English. Multiway alignment supports evaluation in either direction. Speaker diversity and dev/test separation remain unknown. Treat source tags as provisional. Keep test examples away from rule design, tuning and training. The pilot provides no evidence of model quality, translation latency or conversational readiness.

## Phase 4 evidence

A local multilingual model retranslates available text prefixes, using explicit language selection and optional pivots. Provisional gates can defer an uncertain release but cannot prove final correctness. An exploratory punctuation rule permitted an early release later contradicted by the model. Keep such variants away from playback. See the [translation evidence](../reports/phase-4/README.md).


## Phase 3 and 5 evidence

Recognition emitted partials on paced development speech, with frequent revisions and stability conflicts. The [synthesis component](../reports/phase-5/README.md) produced actual PCM for four generic language profiles and replayed earlier commitments with a silent sink. Sustained overproduction delayed input despite a bounded audio queue. Neither early ASR partials nor early output from original phrase fixtures establish safe early translation. Independent review must precede Phase 6.

## 2026-12-22 UTC
The independent baseline review cleared offline integration through Phase 12. A final model string may be wrong. Experimental rendering has no delivery permission. No live or public use is approved.

## 2026-12-23 UTC · Local prototype

The loopback app uses independent source preferences and per-listener subscriptions with ephemeral captions. Replays use verified development audio only. The 30-minute active test exposed substantial cumulative lag in sequential scheduling. Distinguish capture backlog, source schedule slip, private buffer availability and simulated consumption. Human semantic assessment, true simultaneous safety, actual audio I/O and distribution review remain open.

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

## 2026-12-23 UTC · Conversation experiment

The product now binds verified Tiny or Small recognition to individual replay participants. A growing ASR revision may confirm an intact source clause for a separate translation request. A private receiver checks packet continuity and silent consumption. Revisions after commitment are conflicts. An authored reciprocal timing demonstration produced such conflicts on every early view. Development recordings did not establish safe early usefulness. See [Phase 18](../reports/phase-18/README.md).

## 2026-12-23 UTC · Phase 18 microphone fix

The default product is a single-user local microphone translator. It accepts short spoken turns and can speak the result back on this Mac. No remote participant delivery, recording or publication.

## 2026-12-23 UTC · Phase 18 local meaning checks

The default microphone page keeps one current result per tab for an optional local voice or text check. Same-language recognition is available even without a translation pair. The 15 additional input choices are experimental transcription only. See [measurements and review commands](../reports/phase-18/check-meaning.md). Separate silent replay and remote delivery gates are unchanged.

## 2026-12-23 UTC · Quiet speech capture

The local microphone page now checks for changing energy and repeated waveform structure before submission. A bounded gain adjustment targets soft passages within loud phrases. [Browser evaluation and limits](../reports/phase-18/quiet-capture.md) are separate from direct server recognition. No new model, automatic context, remote service or live delivery.
