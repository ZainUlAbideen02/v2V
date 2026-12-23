# Phase 18 · Two-person conversation · 2026-12-23 UTC

**Decision — silent experimentation only.** Two real recognition and translation streams produced private early audio in both directions of an authored generated rehearsal. Both commitments were challenged by later hypotheses. No human meaning or intelligibility evidence exists. None of the paired development recordings yielded a verified early candidate. A reliable conversation remains unproven.

Branch `phase-18/conversation` descends from reviewed `42584a6f2cb031b34ce854baf9b04881e029cb61`. Implementation and verifier checkpoint `839f03152a4618804fbd0e5e3bf7c00aecf1904c`. Each measurement records its own revision and source digests. See [results](results.json) and [rehearsal checklist](REHEARSAL.md).

## Run locally

Use the existing verified Mac environment, cached models and development data. No automatic fetch or installation. The first command starts the app. The second is an alternative startup profile. Open the printed 127.0.0.1 URL, select **Run local demo**, use Stop to cancel and Ctrl-C to shut down. Original rollback is `.venv/bin/python -m v2v.app`.

```sh
.venv/bin/python -m v2v.product
.venv/bin/python -m v2v.product --profile small
```

**One engineering check** from the project root runs the environment, old evidence, ordinary and real tests, private evidence replay, generated-media, prior UI and new profile/browser harnesses and a fresh simultaneous six-view smoke. The existing local Node, Playwright and Chrome environment is required. Missing evidence, test failures or broken invariants return nonzero. No performance or human promotion is implied.

```sh
.venv/bin/python -m v2v.verify_conversation
```

## Acceptance

|Question|Status|Evidence and limit|
|---|---|---|
|Independent languages, corrections and positive controls|PASS|Exact-tag risk hints, extensible registry test, 5/5 correction variants withheld, 2/2 scripted useful units. No language pair branch.|
|UI selection reaches real recognition|PASS|Small then Tiny receipts, explicit unavailable-model refusal, independent retry and quiet controls. Tiny remains default.|
|Verified pre-end buffers in both directions|PARTIAL|Generated English ↔ Spanish met the technical timing check twice. All four early views in each six-view run later conflicted. 0/36 paired development views early.|
|Known forbidden assertions|PASS|0/12 assessed artificial challenges, one uncertain fragment excluded. No natural semantic certification.|
|Overlap, cancellation and routing|PASS|Two HTTP clients, actual profile change during recognition, membership and epoch checks. Delayed callbacks, slow consumers and corruption also tested in isolation. No observed wrong-route or post-revocation receipt.|
|Device and privacy boundary|PASS|Loopback HTTP, synthetic browser AudioData only, isolated model PCM, zero observed device calls. No grants, publication or installations.|
|Three-second useful output|FAIL|0/36 development candidate buffers before three seconds. Human usefulness unknown.|
|Sustained reliability|PARTIAL|One and five minutes completed. Busy admissions, missing buffers and substantial queue debt persisted on retry.|
|15 and 30 minutes|NOT RUN|The mixed five-minute workload did not stabilize. Earlier single-clip results are not comparable.|
|Human meaning, device quality and actual conversation|BLOCKED|Independent linguistic and technical review, authorized device adapter and participant consent outstanding.|

## Before and after

The pre-edit checkout passed 181 ordinary and seven real integration tests, dependency, model and dataset checks and historical verification. The first red regression run failed 47 checks including new span metadata. The original exact punctuation probe emitted 4/5 simulated deltas. The new guard emitted 0/5. The Phase 14 diagnostic still ends with 100 unsupported and 20 insufficient-evidence decisions. On identical 120 historical hypotheses, final-only, agreement, wait-four, adaptive, old logistic and candidate are compared in results.json. The new text controller still deferred 120/120 (77 critical, 32 unassessed, 11 context). It cannot reconstruct new clause-specific MT requests from stored whole hypotheses.

**Four-second offline development protocol.** Fixed language hints, 30 distinct dev recordings, 60 linked directed views, Tiny and Small CPU FP32, one warm-up each. Forced ASR and greedy M2M100 int8 use the original adapter and caps. No official test input or pilot fitting. Repeated prefix decoding is not native streaming. The scorecard includes raw word and character totals, NFC case-folded whitespace-normalized edit rates, processing RTF, first partial/stable latencies, revisions, failures and per-direction corpus chrF2 (orders 1–6, case sensitive, no whitespace).

|Profile|English WER / CER|Urdu WER / CER|Vietnamese WER / CER|Overall WER / CER|RTF|Greedy chrF2|
|---|---:|---:|---:|---:|---:|---:|
|Tiny|15.67 / 6.34%|90.62 / 45.27%|66.67 / 34.72%|58.68 / 28.06%|0.077|24.642|
|Small|8.76 / 2.85%|48.66 / 18.65%|28.94 / 12.96%|28.99 / 11.17%|0.395|36.267|

Tiny reproduced 5/60 capped blank finals. One retry with beam two and blocked repeated four-grams recovered text on 5/5, chrF2 25.221, additional decoder p50/p95 819/3539 ms. Small had 0/60 caps. Raw repetition flags appeared on six Tiny and one Small outputs. Nonempty scores include risky output. The product separately rejects long loops covering at least half the output and at least 60 characters across six or more repeats. No trimming or unrestricted retries. The control preserves ordinary short repetition. Small, retry and quiet detection remain independent opt-ins. Tiny limits decoding pressure. Both engines load once if available, with separate incremental load and warm-up measurements. Legacy Small selection occurred after the Tiny stack warm-up, so legacy startup costs do not estimate Small loading.

**Quiet controls.** One shortest recording per source at 1% amplitude. Tiny recognized 0/10/0 words in en/ur/vi order. A simple threshold change yielded 0/10/78, including severe repetition. The final optional changing-energy gate and causal bounded prefix gain yielded 12/11/18 with 4/10/14 word edits against 11/14/19 words, processing 145/397/368 ms. All three silence and three steady-noise controls stayed inactive. Mixed noise, normal and intermediate gain controls appear in the journals. No onset or consonant guarantee, particularly for quiet speech starting without a preceding floor estimate.

**Two-second actual room protocol.** Separate HTTP clients send concurrently in reciprocal directions on shortest, middle and longest individual recordings per source. Nine unique recordings across 18 directed observations per model. Independent ASR per speaker, direct MT per target, no automatic pivot. The legacy path calls original Stack.run. Release times are relative to each stream origin. Scheduled end is frames / 16 ms at 16 kHz regardless of worker delay.

|Profile|Legacy complete|Updated verified private buffers|Same successful views|Paired median before → after ms|Paired p95 before → after ms|
|---|---:|---:|---:|---:|---:|
|Tiny|18/18|15/18|15|10264 → 10336|22557 → 22025|
|Small|11/18|18/18|11|10433 → 10254|15884 → 15681|

The comparison uses rounded receipt times on the intersection only. Tiny withheld three looped finals. Small's baseline had six discontinuous streams and one nominal completion with 60 dropped frames. The candidate increases the bounded input queue from 150 to 400 frames, fails visibly on overflow and keeps original deadlines. Small's full updated p50/p95 was 14376/34805 ms. This is not a speed win. The first legacy Tiny attempt had clock gaps affecting ten views. An initial Small run stopped after logging five views on worker failure. Both were repeated and retained separately. Full attempts and route counts, including the earlier candidate, remain in the report. Captions in stage totals count raw final hypotheses. See matched.visible_candidate_finals for actual final displays.

**Generated continuing speech.** Each of three original passages was synthesized in a single generic local request, converted to mono 16 kHz and paced without splicing. Text never enters the recognizer or timing policy. Only the harness can inject these arrays. The original candidate waiting for whole target agreement produced 0/6 early. A new clause request translates an intact, previously observed source sentence after confirmation in a growing revision, with both language checks and queue admission. The model request covers that source span alone. Later disagreement with the whole-caption translation is a logged conflict, including possible surface-only differences. No retroactive editing or human correctness inference.

The first revised run produced private buffers at 5166 and 6167 ms in en → es and es → en. The repeat is below. Sample receipt, non-silence and virtual drain are different milestones. Neither is hearing.

|Direction|True end ms|First verified playable ms|In-memory receipt ms|Virtual drain ms|
|---|---:|---:|---:|---:|
|en → es|9492|6326|6328|7992|
|es → en|9704|5258|5259|6637|
|en → vi|9492|8701|8702|9599|
|es → vi|9704|5273|5276|6386|
|vi → en and vi → es|8549 each|withheld|none|none|

Both Vietnamese-source routes encountered loops and caps. Four early commitments were challenged later, leaving zero conflict-free early releases. All model PCM stayed inside the process. The receipt chain checks stream, generation, exact voice, source offset, decision parent, contiguous sample indices, SHA-256 equality, an 80 ms buffer and at least 10 ms above the amplitude floor. The separate generated browser test used AudioData over same-origin HTTP, 4800 samples per direction at 48 kHz, distinct 600 and 1000 Hz signals and silent analysis. The original HTTP jitter test included reordering and a missing packet. No WebRTC or ICE was attempted because external candidate isolation could not be demonstrated. No acoustic path exists.

## Sustained experiment

Tiny, real paced mixed development inputs, alternating target queues, at most two active jobs and one outstanding worker per destination. Start slip precedes inference. Debt is remaining virtual audio at each decision. The receiver counts in-memory consumption separately and rejects admission above 1500 ms debt. Clocks disagreeing by more than two seconds label an interruption. Exact stage times, resource use, p50/p95/max, retry costs and route denominators appear in the scorecard. No clock gaps invalidated these sustained windows.

|Window|Scheduled / busy|Processed / verified|Start slip p95 ms|Debt p95 / max ms|Playable p50 / p95 ms|
|---|---:|---:|---:|---:|---:|
|1 min, 62.19 s elapsed|9 / 0|9 / 8|74|0 / 0|6161 / 10040|
|5 min, 301.75 s|33 / 1|32 / 26|9|13844 / 23177|10279 / 13882|
|5 min, 301.75 s with retry and loop guard|33 / 2|31 / 25|10|284 / 26860|10272 / 20751|

The follow-up changed two factors and cannot isolate their individual latency effects. It made 11 retries and still withheld six processed outputs. Zero eligible early buffers in these windows. Do not extend the workload until repeated output, overlong audio and admission losses are addressed.

## Evidence and reproduction

The verifier checks 13–16 in place and Phase 17 against its Git tree without changing checkout or old hashes. Historical code for an earlier Phase 18 journal is read from its recorded commit if a measured file changed. The raw journals under ignored private/phase-18 contain private model hypotheses. Never share them. The public report includes source and journal checksums, environment and scores only. Each command below creates new private run IDs except the read-only verifiers. Run one model process at a time.

```sh
.venv/bin/python -m v2v.conversation_report
.venv/bin/python -m v2v.verify_conversation --only historical
.venv/bin/python -m v2v.paired
.venv/bin/python -m v2v.level
.venv/bin/python -m v2v.quiet
.venv/bin/python -m v2v.assessment
.venv/bin/python -m v2v.rehearse --legacy --profile tiny
.venv/bin/python -m v2v.rehearse --legacy --profile small
.venv/bin/python -m v2v.rehearse --profile tiny
.venv/bin/python -m v2v.rehearse --profile small
.venv/bin/python -m v2v.authored --profile small
.venv/bin/python -m v2v.sustain --minutes 1
.venv/bin/python -m v2v.sustain --minutes 5
.venv/bin/python -m v2v.sustain --minutes 5 --retry
```

After stability review the longer commands are `.venv/bin/python -m v2v.sustain --minutes 15` and `.venv/bin/python -m v2v.sustain --minutes 30`. Never join interrupted runs. The report writer accepts explicit journal basenames with --write and refuses to overwrite the retained results.

Risk hints cover exact language tags independently from model coverage. They include incomplete lexical and script checks, case heuristics, Unicode normalization for analysis only, and compact-script detection. They cannot resolve every name, unit, split correction or mixed-language context. Original strings and grapheme offsets remain intact. Unsupported backends and unassessed semantics remain separate. No training, official tests, voice identity, external inference or physical device access. Keep live output and publication closed.

**Next test.** Obtain independent bilingual adjudication of the four conflicted generated commitments, then repeat `.venv/bin/python -m v2v.authored --profile small` against the same six views. Record acceptable meaning boundaries and reversals separately from string divergence. Do not promote without independent clearance.

### Final engineering run

On 2026-12-23 UTC the single verification command passed 244 ordinary tests and seven real engine integrations without skips, component and historical verifiers, 17 pinned journals, both prior browser suites, new Tiny/Small and AudioData checks and a new six-view short rehearsal. Chrome was checked at 1200 and 390 px, including keyboard launch. Two earlier UI checks exposed a hidden disclosure intercepting Diagnostics and then detached handler binding. Fixed both and reran unchanged browser assertions. All services were temporary. The engineering pass does not clear the failed usefulness or human gates.
