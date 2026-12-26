# Phase 18 · Forward recognition · 2026-12-26 UTC

**Keep Whisper Small greedy and the existing capture settings.** The microphone now asks for a repeat when the forward decoder produces more than 160 tokens or returns a Unicode replacement character. This happens before translation or readback. No added pass, hints, language changes or new UI. No changes to Check meaning, generated PCM verification, text fallback, replay or the shared Whisper adapter.

## What changed when silence moved

The measured baseline is `608bab17e81d229622337d5b230ac11cf883632a`. The experiment pins that microphone handler and checks all other product code against the same revision. The old side of `capture_study` uses `a194c19`. Only its **new** side reproduces the quiet-capture baseline. None of that earlier gain counts toward this comparison.

The isolated candidate placed the first nonzero sample exactly 200 ms from the start after normal gain. It only added or removed leading digital zeros. It left all nonzero samples, pauses, tails and gain intact, keeping the input unchanged if adjustment would exceed 15 seconds. Background noise can determine the first nonzero sample.

On 10 existing generated scripts, 200 ms of trailing zeros made no feature difference because Whisper pads to 30 seconds. A 20 ms lead changed no transcripts this time. A 200 ms lead changed two and raised edits from 16 to 18 in 59 words. The aligned version made 17 edits, with two cue flags versus one originally. Each shifted waveform aligned to the identical sample array.

## Matched recognition results

Cells show baseline → aligned edits (rate) / reference size. WER and CER retain punctuation after NFC, case folding and whitespace normalization. Plain scores use Unicode punctuation as word separators. First and last compare plain boundary tokens. Flags count phrases with at least one possible critical cue mismatch. Fewer / more counts individual examples with fewer / more punctuation-sensitive word edits. Every blank counts as empty.

### Pinned development speech

10 English, 9 Urdu and 10 Vietnamese recordings met the microphone limits. One further Urdu recording exceeded 15 seconds. Two linked translations per recording follow the reviewer's protocol, with the first direction through the app and the second through the same translator. Corpus chrF2 measures character overlap on all 58 pairs. The separate diagnostic using reference transcripts only as translation input scored 44.84. References never reached recognition.

| Source | WER | CER | WER plain | CER plain | First / last | Flags | Fewer / more | chrF2 |
|---|---|---|---|---|---|---|---|---|
| en | 22 (10.14%) → 22 (10.14%) / 217 | 38 (3.09%) → 38 (3.09%) / 1230 | 19 (8.64%) → 19 (8.64%) / 220 | 31 (2.57%) → 31 (2.57%) / 1206 | 0/0 → 0/0 | 2 → 2 | 1/1 | 45.65 → 44.99 |
| ur | 85 (45.70%) → 88 (47.31%) / 186 | 155 (17.44%) → 161 (18.11%) / 889 | 72 (38.71%) → 76 (40.86%) / 186 | 134 (15.49%) → 140 (16.18%) / 865 | 5/2 → 4/3 | 2 → 2 | 1/3 | 29.40 → 28.53 |
| vi | 81 (29.67%) → 81 (29.67%) / 273 | 162 (13.20%) → 166 (13.53%) / 1227 | 66 (24.18%) → 68 (24.91%) / 273 | 145 (12.07%) → 150 (12.49%) / 1201 | 2/8 → 2/8 | 3 → 3 | 4/5 | 34.23 → 32.21 |
| all | 188 (27.81%) → 191 (28.25%) / 676 | 355 (10.61%) → 365 (10.91%) / 3346 | 157 (23.12%) → 163 (24.01%) / 679 | 310 (9.47%) → 321 (9.81%) / 3272 | 7/10 → 6/11 | 7 → 7 | 6/9 | 36.98 → 35.69 |

Both arms recognized all 29. Six recordings improved, nine worsened and 14 tied. The same seven recordings triggered flags. Alignment avoided one first-word mismatch but added one last-word mismatch. Translation blanks fell from one to zero, yet chrF2 declined for each language. There is no evidence to promote alignment.

### Reserved generated speech in muted Chrome

Twelve new scripts were frozen privately before tuning. Each ran at original level and 0.006 peak, rotating 16, 44.1 and 48 kHz, including direct non-English pairs. Each browser got identical frames through capture, PCM conversion, loopback `/phrase` and display. Readback was off. No translation references were available for this panel.

| Source | WER | CER | WER plain | CER plain | First / last | Flags | Fewer / more |
|---|---|---|---|---|---|---|---|
| de | 16 (72.73%) → 16 (72.73%) / 22 | 43 (34.13%) → 43 (34.13%) / 126 | 15 (68.18%) → 15 (68.18%) / 22 | 38 (33.33%) → 38 (33.33%) / 114 | 3/2 → 3/2 | 0 → 0 | 0/0 |
| en | 17 (34.00%) → 17 (34.00%) / 50 | 39 (15.73%) → 37 (14.92%) / 248 | 17 (30.36%) → 17 (30.36%) / 56 | 32 (13.79%) → 30 (12.93%) / 232 | 0/1 → 0/1 | 4 → 4 | 0/0 |
| es | 13 (54.17%) → 17 (70.83%) / 24 | 18 (16.07%) → 22 (19.64%) / 112 | 11 (45.83%) → 16 (66.67%) / 24 | 15 (14.71%) → 20 (19.61%) / 102 | 0/3 → 0/4 | 3 → 4 | 0/2 |
| fr | 16 (61.54%) → 17 (65.38%) / 26 | 47 (41.96%) → 49 (43.75%) / 112 | 19 (67.86%) → 19 (67.86%) / 28 | 45 (41.67%) → 45 (41.67%) / 108 | 0/4 → 0/4 | 4 → 4 | 0/1 |
| ur | 20 (90.91%) → 20 (90.91%) / 22 | 52 (56.52%) → 65 (70.65%) / 92 | 20 (90.91%) → 20 (90.91%) / 22 | 48 (55.81%) → 59 (68.60%) / 86 | 2/4 → 2/4 | 4 → 4 | 0/0 |
| all | 82 (56.94%) → 87 (60.42%) / 144 | 199 (28.84%) → 216 (31.30%) / 690 | 82 (53.95%) → 87 (57.24%) / 152 | 178 (27.73%) → 192 (29.91%) / 642 | 5/14 → 5/15 | 15 → 16 | 0/3 |

Normal edits rose from 40 to 43 out of 72. Quiet edits rose from 42 to 44 out of 72. Both arms submitted all 24 exactly once with complete boundaries. One quiet German recognition was blank in both. Alignment added one blank normal Urdu recognition. Missing translations including these failures went from two to three, with one quiet English translation missing in both. Neither arm submitted on any of 21 separate detector-only silence and noise controls.

Ordered literal misses for the reserved panel were names 9 → 10/10, negatives 6 → 5/18, corrections 6 → 6/6, amounts 5 → 5/6, times 5 → 5/6, decimals 2 → 2/4, number sequences 2 → 2/2 and repetitions 3 → 3/4. These overlap. One Spanish name sequence was lost and one Spanish negative recovered. Literal checks count alternative renderings as misses and cannot establish meaning. Automatic cue flags also missed errors, including the empty German result.

Three separate mixed-volume and long English controls were captured and translated once each with no duplicates. Only the soft tail improved, by one punctuation edit. Total edits were 3 → 2/54 words and 10 → 9/292 characters, unchanged at 2/54 and 9/281 without punctuation. Both missed the final word literally on the 40-word correction.

### Timing

Each pair ran twice in reversed order. Quality counts each waveform once. Timings use measured active calls, including failures. Possible wall-clock gaps on this Mac limit continuous-operation claims.

| Measured p50/p95 ms | Baseline | Aligned | Repeat 1 | Repeat 2 |
|---|---|---|---|---|
| Development server, first target with speech requested | 1997/3205 | 1939/3095 | 1995/3206 → 1937/3009 | 2063/3141 → 1941/3089 |
| Reserved browser, submission through displayed result | 1019/3289 | 1033/4310 | 1005/3065 → 1033/4312 | 1034/2863 → 1024/3882 |

Browser p95 rose 31%, missing the proposed 5% target. This excludes endpoint wait, playback and hardware. Frame replay is accelerated. The older study’s ready metric adds an estimated endpoint delay.

### Why the Vietnamese to Urdu translation disappeared

The first transcript substituted a final two-word name and triggered a numeric cue flag. Its 46 tokens showed no cap or malformed bytes. Translation finished on its first attempt without reaching its cap. Repetition spanned 360 of 421 characters, triggering the app’s existing loop rejection. The corresponding reference transcript also produced a loop (420 of 486 characters). The historical 44.84 diagnostic scores raw translator outputs, including that nonempty result.

Applying the same repetition filter to all 58 reference-input outputs yields 45.18 chrF2 with one blank retained, versus 44.84 with zero raw blanks. Removing a long repetitive output can raise corpus precision even while a translation is missing. This diagnostic cannot establish overall accuracy.

### Forward guard and limitations

Controlled malformed UTF-8 and a capped prefix previously passed as complete. An initial attempt to reuse the existing check assumed a 316-token cap. That was wrong for this installed decoder. Real Small returned 4, 6, 10 and 16 IDs at limits 8, 12, 20 and 32 on a 47-token example. With the end token deliberately suppressed, limits 319, 320 and 448 returned 159, 160 and 224. The API strips the end token and exposes no completion marker.

The microphone now requests 322 in a request-local wrapper, reserving one extra token in the same greedy call. A 161st token means the old output would have been a prefix. The app asks for a repeat, withholding translation and readback. Controlled tests preserve complete 159- and 160-token results and propagate unrelated errors. This depends on the installed backend. Recheck on any library change. The longest natural output across 116 development calls was 82 tokens. No evidence of a natural cap or measured WER gain here.

**Final guarded app.** The reviewer probe reproduced 188/676 word edits, 36.98 chrF2 and one translation failure. Server p50/p95 went from 1961/3035 to 1895/3174 ms. The same eight short generated phrases went from 878/976 to 894/934 ms forward and 916/990 to 899/1027 ms extra for Check meaning. These are separate before/after runs.

A separate single alternating-order Chrome comparison against `608bab1` measured 1015/2868 → 1031/2954 ms across the 24 reserved and three edge cases. All boundaries, transcript strings and translation presence matched. The original quiet German blank and two missing translations including that blank remain. Both server and browser changes were within 5% on these runs. No speedup claim.

Dependency checks, 315 ordinary tests, 14 real integrations including forced overflow, muted Chrome and 17 historical journals passed. All eight original capture commands passed. All 75 historical generated trials and three edge controls translated with identical pre/post capture and quality totals. These are separate from the reserved panel.

These few development recordings have unknown speaker separation. Synthetic voices and accelerated frames do not represent room acoustics or the full language inventory. No official test data, physical devices, playback, human listening, installs, training or external comparisons.

## Reproduce locally

Run serially from the root with the approved local environment and weights. The reserved scripts, reviewer probes and logs stay ignored on the project Mac.

```sh
.venv/bin/python -m pip check
.venv/bin/python -m pytest -q
.venv/bin/python -m pytest -q integrations/asr_real.py integrations/mt_real.py integrations/tts_real.py integrations/cascade_real.py integrations/meaning_real.py
.venv/bin/python -m integrations.mic_browser
.venv/bin/python -m v2v.verify_conversation --only report
.venv/bin/python -u - < private/review-check-meaning-a194c19/probe.py
for group in original fresh holdout edges; do
  .venv/bin/python -m integrations.capture_study --group "$group"
  .venv/bin/python -m integrations.capture_study --group "$group" --real
done
for mode in boundary direct browser reference; do
  .venv/bin/python -m integrations.recognition_study "$mode"
done
.venv/bin/python -u - < private/recognition-608bab1/check.py
.venv/bin/python -u - < private/recognition-608bab1/force.py
.venv/bin/python -u - < private/recognition-608bab1/verify_guard.py
.venv/bin/python -m v2v.product
```
