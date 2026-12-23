# Final validation · 2026-12-23 UTC

Use [the handoff](../OVERNIGHT.md) for launch and regression commands. See [listening protocol](LISTENING.md). Run `.venv/bin/python -m v2v.validate_final` for the current evidence. Historical verification uses `.venv/bin/python -m v2v.review` to load exact committed sources into temporary private directories. No branch switch or old digest changes. The study at Phase 11 used the Phase 8 scheduler unchanged. Later integration changes correct 48 kHz input, limit malformed requests and handle caption-only and failed rendering. The stress workload was 16 kHz with an installed voice. It was not rerun for another 30 minutes on the final revision.

## Sustained pacing

The source was the shortest dev recording, repeated without cached answers, English to Urdu, 4 s inference stride. Each 3.84 s clip finished before a stride update. No early speech. CPU load and warm-up took 943 and 192 ms. The run completed 417 repetitions in 1803.96 seconds on the monotonic clock. Actual wall time spanned roughly three hours with gaps consistent with machine sleep. This is cumulative active pacing, not uninterrupted uptime. The source schedule slipped 202.21 seconds by the last start. No capture drops. Peak capture backlog 436 ms. First playable p50/p95 4311/4351 ms. Simulated listener debt peaked at 6639 ms. 138 submissions deferred. No audio was heard.

| Active minute | Completed trials by cutoff | Last start slip, s | Deferred |
|---|---:|---:|---:|
| 1 | 13 | 5.92 | 4 |
| 5 | 69 | 33.44 | 23 |
| 15 | 207 | 100.74 | 69 |
| 30 | 416 | 201.73 | 138 |

Nested cutoffs use completed wall fields in the private monotonic journal. The final repetition crossed 30 minutes. [windows.json](windows.json) also groups rows by nominal source deadlines, which counts delayed work differently. RSS samples include initialization effects. No inference of leak freedom.

Separately, the [deadline experiment](../../v2v/load_control.py) used two overlapping worker slots and 2 s stride for the same shortest clip as the 62.64 s Phase 8 baseline. It scheduled 16 instead of 12 inputs, bringing peak start slip from 15,199 to 10.18 ms. First playable p50/p95 from planned deadlines was 5102/5437 ms. Five of 16 virtual submissions were deferred because output still outpaced consumption. This protects scheduling, not meaning. Browser uses independent on-demand replays.

## Reproduction for maintainers

In a coordinated research checkout with historical evidence preserved, run the commands below. Several writers replace the named local study summaries. The 30-minute source journal belongs to the original Phase 11 tree. For that run use `.venv/bin/python -m v2v.stress --minutes 30 --stride 4` and `.venv/bin/python -m v2v.windows JOURNAL_FILENAME` with its printed basename in a checkout at that commit. Reproduce the shorter studies at the final code.

```zsh
.venv/bin/python -m v2v.diagnose
.venv/bin/python -m v2v.voice_validation
.venv/bin/python -m v2v.load_control
.venv/bin/python -m v2v.continuous
.venv/bin/python -m v2v.validate_final --save
.venv/bin/python -m v2v.validate_final
```

The classifier reproduced all 21 previous failed calls at the output length guard. No forced retries or weaker truncation. The sealed historical diagnostic requires the prior private trace. The formant study used four original scripts from Phase 5, changing speed from 175 to 185, pitch from 50 to 54 and separate versus joined phrase requests. All 16 generated nonempty native-rate PCM with zero rail clipping. Peak, lead, duration, tail, first callback, first join step and active time appear in summary.json. No claim of word completeness or listener preference. Consent tests use only fictitious scope, expiry and withdrawal with a disabled preservation method. No biometric data or live device work.

## Continuous shadow experiment

Four short English development clips joined without inserted gaps lasted 21.12 s. The system rendered unreviewed segment finals to Urdu while later frames arrived independently. At six-second windows there were seven partials, five segments, four pre-end playable buffers, zero flagged conflicts, first playable at 5010 ms and estimated end debt 8362 ms. At 24-second windows there were nine partials, three segments, two pre-end buffers, one ASR stability conflict, first playable at 5006 ms and 6301 ms estimated end debt. No failed renders. This illustrates the difference between segment-final synthesis and a linguistically safe commitment. No early deliveries were authorized. These are stitched read recordings, not natural conversation.

## Final checks

The first 48 kHz artificial tail regression found missing rate propagation. Corrected, with 96 input samples of filter delay recorded. Mixed caption-only room subscriptions now avoid unnecessary voice requests. Render failure preserves translated captions. Browser verification had intermittent timeouts during wall-clock gaps. Increased the browser test time budget and required a playable result explicitly. The final Chrome flow passed and Ctrl-C closed the listening port. Real engine integrations include separate unscored Japanese to Spanish and Spanish to German text checks.
