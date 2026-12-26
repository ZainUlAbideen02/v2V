# Quiet microphone capture · 2026-12-23 UTC

Compared with reviewed local commit `a194c197b2276bb971dd762e92f1f941e8610b6a`. Its tree matches GitHub commit `c733447f6f1dc8a4f8efd15d708ec8b26d6ec3d1`. Local follow-up only. No physical microphone, speaker, official test data, model changes or automatic hints.

## Generated browser evaluation

In muted Chrome, the old and current page each received the same 20 ms frames in memory. Real runs exercised capture, browser conversion to 16 kHz, loopback /phrase, Small greedy recognition and text translation. Speech output was off for matched timing. The test rotated 16, 44.1 and 48 kHz across examples. Sources included English, French, Spanish, German and Urdu, with direct non-English pairs. Aggregate reference sizes were 130 words and 682 characters. Drops count as empty hypotheses.

| Input peak | Complete audio before → after | Partial / dropped before → after | WER before → after | CER before → after | First / last word mismatches before → after | Possible critical changes before → after |
|---|---|---|---|---|---|---|
| Original | 25 → 25 | 0 / 0 → 0 / 0 | 26.92% → 26.92% | 14.81% → 14.81% | 1 / 6 → 1 / 6 | 4 → 4 |
| 0.012 | 2 → 25 | 4 / 19 → 0 / 0 | 90.00% → 27.69% | 84.75% → 14.81% | 23 / 22 → 1 / 6 | 17 → 4 |
| 0.006 | 0 → 25 | 0 / 25 → 0 / 0 | 100% → 29.23% | 100% → 15.98% | 25 / 25 → 1 / 7 | 18 → 5 |

All 75 new runs produced an initial transcript and translation. No duplicate or extra submissions. Complete means one segment covering the first and last frames above 0.3% of that recording's peak. Partial losses in the main panel were at onset. WER and CER preserve punctuation, first and last word checks ignore it. Both versions use the same new tentative cue rules against the generated input scripts. These flags can miss errors and produce false positives.

The original ten scripts, nine fresh development examples and six held out until after fixing the detector are reported separately below. The nine included a short reply, repetition and a correction. The holdout had 29 words. Normal recognition still made 11 edits there. Do not extrapolate from synthetic speech to a room or to untested languages.

| Group | Word edits at normal, 0.012, 0.006 before → after | Normal ready p50/p95 before → after | New 0.012 ready p50/p95 | New 0.006 ready p50/p95 |
|---|---|---|---|---|
| Original 10 | 18,52,59 → 18,20,20 | 1504/1647 → 1481/1571 | 1527/1634 | 1445/1663 |
| Fresh 9 | 6,36,42 → 6,6,7 | 1498/1619 → 1529/1603 | 1482/1579 | 1439/1554 |
| Held out 6 | 11,29,29 → 11,10,11 | 1449/1542 → 1479/1608 | 1417/1498 | 1413/1506 |

Ready time in milliseconds is estimated from replayed audio time after the last active frame plus measured browser submission through displayed text. It excludes hardware and readback. Former quiet successes were too sparse and incomplete for a fair latency comparison. Normal median differences were within 31 ms. A separate real-time generated stream test exercised the browser worklet, normal queued readback and a quiet 0.006 stream with actual first recognition and Urdu output.

## Detector and tradeoffs

The reviewer’s stub probes reproduced 10, 3 and 0 submissions out of ten at both 16 and 48 kHz. They now return 10 at every tested level. Intercepted Chrome requests at 48 kHz for the first very quiet sample went from zero to one. In the separate detector-only controls across three rates, steady hum and a noise step each triggered three old submissions. The candidate triggered zero of 21 across silence, hum, fan, clicks, keyboard-like bursts, changing noise and noise steps.

Quiet onset uses recent background energy, variation and short-lag periodicity. A first attempt shifted three normal starts by 20 ms and increased fresh word edits from six to eight. Keeping pre-roll anchored to the ordinary onset restored six. Purely capturing a soft beginning or late correction beside a loud clause still lost four of seven words in each case. Limited, ramped gain for sustained soft voiced sections reduced each to zero edits on those same two constructed examples. This can amplify background sounds. Whispers without periodic energy, real keyboards, overlapping voices and noisy rooms remain unverified.

A separate 40-word correction crossing 12 seconds changed from two submissions to one and four word edits to two. The final word differed literally in both. New ready time was 2887 ms for the whole turn. The old last fragment took 1383 ms after the end, excluding work on its first fragment. Turns prefer a pause after 12 seconds and have a hard 14.98-second bound that can still cut a word. Long turns can take longer to finish.

## Meaning checks

Decimal fractions preserve significant leading zeroes. Supported grouping conventions, Unicode digits, currency markers, clock forms, possible initial names and selected German and Vietnamese negatives have controlled regressions. Ambiguous formats outside known conventions stay literal. These comparisons have limited vocabulary and cannot determine meaning or reliably identify names.

The English to French bottle diagnostic reproduced the original failure. Recognition of the source preserved the request. The written French retained the quantity. Rechecking the same in-memory generated buffer twice gave the same divergent result, with quantity and negation warnings. A separate written reverse translation preserved both cues. This isolates the disagreement to synthesis or recognition of its audio. No human listening assessment distinguishes them. The app still uses only actual generated audio when available and never silently swaps in the diagnostic.

## Direct server comparison

The reviewer’s matched development probe still produced 188 edits in 676 words on 29 eligible recordings, 27.81% WER. English 10.14%, Vietnamese 29.67%, Urdu 45.70%. One recording exceeded 15 seconds. Across 58 reference pairs, chrF2 remained 36.98 with one Vietnamese to Urdu blank. Supplying reference transcripts to translation alone gave 44.84 with no blanks. The measured gain is in browser capture. Direct inference with readback requested took 1873/3002 ms p50/p95, previously 1930/3220. The eight short generated probes took 829/917 ms forward and 887/956 ms extra for checking. Timing variation does not establish a speedup.

## Reproduction

Run one process at a time from the project root. Detector-only runs stub submission. The real runs use the same generated scripts and real loopback models. The independent review probes and their records stay in the ignored review folder.

```sh
.venv/bin/python -m pip check
.venv/bin/python -m pytest -q
.venv/bin/python -m pytest -q -s integrations/asr_real.py integrations/mt_real.py integrations/tts_real.py integrations/cascade_real.py integrations/meaning_real.py
.venv/bin/python -m integrations.mic_browser
.venv/bin/python -m v2v.verify_conversation --only report
for group in original fresh holdout edges; do
  .venv/bin/python -m integrations.capture_study --group "$group"
  .venv/bin/python -m integrations.capture_study --group "$group" --real
done
.venv/bin/python -m v2v.product
```

Dependency checks, 301 ordinary tests, 13 real integrations, the muted browser suite and all 17 historical journals passed. The browser suite checks local-only requests, exact route handling, text fallback, Stop, swap, stale results, the two-phrase flow and the manual comparison link without visiting Google.
