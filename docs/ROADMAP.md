# V2V roadmap

## Current priority · 2026-12-27 UTC

Phase 18 is a local microphone prototype. Compare recognition on conversational speech and have multilingual listeners check clarity, numbers and names before changing defaults. Measure the wait for the first audible reply. See the [latest comparison](../reports/phase-18/neural-upgrade.md).

## Original plan and dated checkpoints

Phase 0 is conceptual. Phase 1 was independently accepted at 407dce5. Phase 2 text and tooling were accepted. Speech stays provisional. Phases 3–5 are authorized for independent component development. Discover capabilities dynamically for independently chosen input and output languages, without a default pair or required bridge. Later gates are proposed experiments. Confirm licensing, consent and resource budgets before adopting any data or model. Each row depends on the previous accepted phase unless noted.

| Phase and status | Objective, inputs and deliverable | Test and acceptance criteria | Next step |
|---|---|---|---|
| 0 · Concept recorded | Define simultaneous translation, compare cascade, direct and hybrid options. No assets required. Produce scope and research leads. | Check that both directions, negation risk, latency goals and four timing actions are specified. Prior toy assertions do not validate semantics. Primary-source checks pending. | Establish Mac evidence. |
| 1 · Accepted | Use native Python, PyTorch and synthetic signals. Deliver CLI, environment snapshot, tests and local evidence. | Reproduce CPU and available MPS across three sizes with 30 timed samples each. Verify 60+ seconds per rate, defaults, RTF, raw statistics and tests. See [results](../reports/phase-1/README.md). | Retain both backends for later evaluation. |
| 2 · Text accepted, speech provisional | Audit licensed speech and translated references for Urdu, Vietnamese and additional languages. Produce small versioned evaluation manifests and splits. | Validate every duration, format, reference and license field. Detect zero duplicate clips or shared speakers across splits. Count critical utterance types. | [Pilot results](../reports/phase-2/README.md). Retain frozen text scope and resolve missing speaker evidence before speech certification. |
| 3 · Exploratory, review pending | Use approved clips, VAD and local ASR candidates. Produce partial and stable transcript traces. | Replay continuous and noisy clips. Measure WER or CER, first partial, stability delay, RTF and peak backlog by language. Require partial output before endpoint on continuous fixtures. | Pass stable and revisable text to MT. |
| 4 · Exploratory, review pending | Compare incremental direct and pivot MT on frozen transcripts and references. Produce pair-specific quality and revision reports. | Score chrF, revisions and critical meaning errors in both directions. Require zero reversed negations on the agreed safety fixtures. | Freeze committed text fixtures. |
| 5 · Exploratory, review pending | Stream approved text through candidate local TTS voices. Produce timed audio and intelligibility results. | Measure first audio, gaps, RTF and pronunciation on every target language. Check no repeated or missing committed segments. | Review paced backlog, pronunciation and safety before integration. |
| 6 · Integrated offline | Compare the cascade against eligible direct speech models on the same paired speech. Produce latency and quality curves. | Measure first meaningful audio, critical delay and end lag at p50/p95. Assess the initial under-three-second target and document unsupported pairs. | Select baselines for timing research. |
| 7 · Shadow policies | Use held-out speakers and prefix traces for wait-k, agreement and learned policy comparisons. Produce a controller evaluation. | Compare errors, lag, revisions and backlog. Reject policies that rewrite played audio or increase critical errors. Promote a learned model only with measured benefit. | Profile the best valid policy. |
| 8 · Paced trials | Optimize measured bottlenecks through caching, precision, scheduling or bounded queues. Produce before/after profiles. | Run 1, 5, 15 and 30 minute replays. Check bounded queues and compare memory, p95 delay and quality without new critical regressions. | Set resource budgets for live use. |
| 9 · Loopback replay | Connect two independent consenting speaker tracks to the evaluated local engine. Deliver two-way audio. | Test overlap, corrections, interruption and echo. Require both directions and zero translated feedback loops in scripted sessions. | Expose controls to clients. |
| 10 · Local app | Build a standalone local web client with room, language, consent, mute, reconnect and status controls. | Exercise two clients. Verify every control and zero outgoing audio while muted. | Add room routing tests. |
| 11 · Shared replay | Route multilingual rooms by speaker and target language with isolated subscriptions. Deliver capacity measurements. | Test three or more participants, overlapping speech and shared targets. Require zero wrong-recipient deliveries. Report stream count, memory and p95 delay under load. | Define supported concurrency. |
| 12 · Validation partial | Evaluate consent-based voice preservation, expressive speech and fallback voices. Deliver long-run regression results and documentation. | Test opt-in, refusal and withdrawal with zero unauthorized uses. Repeat 30-minute multilingual sessions and compare quality, continuity and lag against generic voices. | Review release readiness and unresolved risks. |

## 2026-12-23 UTC · Evidence boundaries

The table retains the intended acceptance targets. [Overnight results](../reports/OVERNIGHT.md) distinguish measured, failed and deferred checks. Phases 6–12 are silent experiments. No live delivery, public release or identity processing has clearance. Final-only rendering does not meet the simultaneous objective.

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

## 2026-12-23 UTC · Phase 18 partial

The two-client silent path works. Keep simultaneous meaning and reliability open. Independently adjudicate the four early generated commitments, resolve repeated generation and admission debt, then repeat matched five-minute stress before longer trials. No new phase, devices, distribution or live translation authorized. [Evidence](../reports/phase-18/README.md).

## 2026-12-23 UTC · Phase 18 microphone fix

Local microphone mode implemented. Generated Chrome microphone flow verified. Physical audio, linguistic review and simultaneous conversation remain unverified.
