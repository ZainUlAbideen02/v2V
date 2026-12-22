# Phase 4 · Incremental translation

Research comparison only. [Measured groups](RESULTS.md) · [Aggregate JSON](summary.json) · [Artifact terms](../phase-3/MODELS.md) · [Setup](../COMPONENTS.md)

## Run independently

Use the existing verified development cache and the reviewed private recognition trace named in the Phase 3 summary. A missing trace is an error. No replacement with clean text. The following commands run offline.

```zsh
.venv/bin/python -m v2v.lab mt demo
.venv/bin/python -m v2v.lab mt quick
.venv/bin/python -m v2v.lab mt full
.venv/bin/python -m v2v.lab mt verify
.venv/bin/python -m pytest -q
.venv/bin/python -m pytest -q integrations/asr_real.py integrations/mt_real.py
```

The artificial experiments were generated separately with `python -m v2v.regressions`, `python -m v2v.continuation` and `python -m v2v.boundary` using .venv/bin/python. Those maintainer commands update their own aggregate files. Keep original evidence for review. Detailed text and span histories stay under private/phase-4/.

## Comparison design

- The [100-language source model](https://huggingface.co/facebook/m2m100_418M) is evaluated only on compatible routes. The loader intersects its codes with the local vocabulary. All 60 clean dev rows get an independent whole-input direct call, two policies sharing identical incremental inferences, and a two-leg direct-model pivot via the third language. The caller explicitly requests this comparison. Same-language routes pass through. The optional demo accepts --source, --target and --pivot. Model output is internal text only.
- CTranslate2 CPU, four intra-op threads, one worker, INT8 weights with float32 computation. The native SentencePiece model supplies pieces. Prefix the source language token, append EOS and force the target language prefix, then remove the control token. Greedy search with at most 512 input and 256 output tokens. Reject overlong, empty, malformed or capped results. One warm-up. No remote requests, model training, unrelated speaker context or silent truncation.
- Clean text arrives at thirds of extended grapheme length, at a synthetic 65 ms per grapheme. Retranslate the complete available prefix. Reuse only an identical immediately preceding input within the same stream and route. A changed source always invalidates cached output. No reference is supplied to inference. Final-only direct and pivot runs start at the last scheduled input. Pivot cost includes both legs.
- Separately replay the 4 s stride recognition outputs from 30 dev clips. Match each against its two development speech_translation targets by source recording key, alignment and source language. No positional joins. Retain actual offline ASR clocks rounded to milliseconds. The event stream uses a 1000-tick/second source clock. These clocks describe offline processing. They do not measure spoken-word timing. Score against the linked references, not the independently sampled text subset.
- Offline replay calculates each scheduled completion as max(previous completion, input availability) plus actual backend time. Raw event ms is measured from policy creation. Scheduled milliseconds distinguish replay waiting from compute. First tentative, first commit, backlog and end lag use the scheduled clock. First coverage counts supported source graphemes. Maximum wait includes the final gap. The separate paced exercise repeats an original three-update prompt seven times with actual three-second input deadlines. Each repetition has a fresh stream. It does not measure a live conversation.
- Corpus chrF2 uses case-sensitive Unicode code points after removing whitespace, summed clipped character n-gram counts over orders 1 through 6 with nonempty candidate and reference totals, then harmonic combination of mean precision and recall with beta 2. Scale 0–100. No word n-grams or smoothing. Revisions count hypotheses replacing an existing suffix, including empty invalid results. Erasure counts lost graphemes. A conflict means the new hypothesis contradicts committed history. It cannot identify every semantic error. Use the JSON for sums, denominators, p50 and linear p95.

## Release gate

Both policies require at least twelve stable source graphemes and matching target text through a clause break. The fixed wait-k variant also holds four source graphemes beyond the first source break. The agreement variant can release at the stable break. Both keep partial, revised, committed and delivered states separate. WAIT or REVISE may coexist with an event describing tentative output. A three-second source budget causes explicit deferral. Stable history is immutable. IDs include generation and sequence, preserving genuine repeated words. Explicitly incomplete fragments cannot be authorized by flush. An explicitly finished input permits its remaining translation unless there was a conflict. A model can still produce a wrong final result.

The provisional gate screens digit forms, punctuation, a small language-specific cue list, capitalization and some script mixtures. Unknown linguistic checks defer early release. It does not fully understand names, abbreviations, implicit polarity, disfluency, units, clause order or every script. A late correction can reverse an earlier hypothesis. Do not enable autonomous speech on this evidence.

## Original safety challenges

[Ten original challenges](../../v2v/regressions.py) cover prohibited action, quantity revision, repeated name, late negation, direction change, question, alternate digit script, mixed language, no-whitespace input and dates. The deliberately repeated partial must never be committed even at timeout. The final script must appear exactly once. [Challenge totals](challenges.json) show zero forbidden early releases in 20 scripted trials across both policies, 20 budget deferrals and 20 correct scripted completions. Zero scripted polarity reversals on four prohibition and delayed-negation policy trials. A separate low-risk script released a nonempty prefix early. These unit checks use supplied target strings.

The same ten source challenges with real model output, including Japanese outside the pilot, produced zero forbidden early commits in 20 policy trials. Completion here only checks delivery against the model's final string. Qualified semantic judgments and rates of real polarity reversal remain unavailable for all languages. The real continuing probe waited to the end.

On [ten more unscored multilingual probes](continuation.json), exact punctuation agreement also made zero early releases. A [separate exploratory policy](boundary.json) held back changed punctuation when only a period became a comma after an otherwise matching clause. It released early on two of those ten real output traces. One subsequent hypothesis contradicted committed history. This variant was devised after inspection and was excluded from the primary benchmark and synthesis handoff. Early output is technically possible but safety and usefulness remain unresolved.

## Findings · 2026-12-22 UTC

Verified full run 20261222T195532713468Z has 307 records. All six directions had ten clean inputs each. Whole direct and both prefix schedules scored 44.35 chrF2. The two-leg routes scored 39.53, with median total compute 1,036 ms versus 534 ms direct. Both prefix policies revised 117/180 updates and erased 5,366 graphemes. Neither released early on any of the 60 clean streams. Median scheduled first tentative and commit were 2,960 and 8,819 ms. Median and p95 end lag were 517 and 1,151 ms. Seven paced repetitions completed in 64.41 seconds total with no early commits. Each repetition drained before the next.

On 60 separately matched recognition replays, chrF2 fell to 24.64. There were 21 failed requests in 160 calls and 55 nonempty final commits. Four empty finals were from Urdu input and one from Vietnamese. Median and p95 modeled backlog reached 688 and 6,173 ms. These clocks include compressed offline recognition arrivals. All 55 commits are for isolated, silent component testing only. No commits on the other five. Preserve all failures and the unmodified schedules. The private full run stores v1 commit and finish events including both measured and scheduled clocks. The artificial handoff is available without weights via `v2v.regressions.useful()`.

The native Mac suite passed 103 ordinary tests and two real integrations with no skips. This includes the previous 86 tests. The restricted runner aborted at torch import. Checkpoints remain exploratory. Next investigate decoding failures, segmentation, lexical safety and independent semantic review before trusting an early release.

A [separate diagnostic](probe.json) reran the 21 failed inputs. All 21 hit the invalid-or-capped generation guard again. That guard combines missing or unexpected language prefixes and length limits, so the precise split is unknown. Eight additional original continuing inputs across the same languages yielded seven final completions, one failed update and no early releases. An initial uncaught guard error led to explicit failure counting. To repeat on the recorded run, use `.venv/bin/python -m v2v.probe_mt` in a maintainer checkout. This updates the diagnostic summary.
