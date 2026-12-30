# Phase 18 · Quality sprint · 2026-12-27 UTC

**Research preview only.** Small, direct M2M100 and eSpeak NG remain the defaults. The reviewed cleanup tree matches `7ca3682` after attribution repair. This work includes the subsequent historical verification fix at `d6154a1`. Previous [neural results](neural-upgrade.md) are separate. The existing Small preview on 8820 was left alone.

### Reproduce locally

Apple Silicon, 10 physical cores, macOS 27.3, Python 3.12.16, NumPy 2.5.5, CTranslate2 4.9.4 (experimental MPS Turbo), SentencePiece 0.2.3, ONNX Runtime CPU 1.32.0, espeakng-loader 0.2.4, Chrome 159.0.8154.113. Run from the root with the existing verified assets and ignored private panels. No downloads, devices, audible tests, official test data or listener contact.

```sh
.venv/bin/python -m v2v.product --port 8830 --turbo-for ur,en,vi,es --neural-voice ur=matcha,en=en-US/Eleanor,es=es-ES/Lucia,fr=fr-FR/Camille,de=de-DE/Lena,hi=hi-IN/Priya --mac-voice ar=ar-001,vi=vi-VN
```

Stop that process to free the port. Omit `--turbo-for` to return to Small everywhere. Omit both voice options too for eSpeak. To reproduce the old worker settings use three intra-op threads and disable the CPU arena in `v2v.neural.session`.

The registry exposes 99 recognizer codes eligible for Turbo, 100 translation codes, 8,316 distinct direct microphone translation directions and 141 eSpeak profiles. Selection is exact. Same-language requests bypass translation. Only the paths below were exercised. Forward and reverse request validation now share `Registry.supports_phrase`. Nine initial isolated test cases cover exact routes, variants, absent edges, recognizer failure and reverse selection.

### What changed in quality

On 29 reused read development recordings (one Urdu recording over 15 s excluded), Turbo reduced errors from 188 to 109 over 676 words, 27.81% → 16.12%. Turbo loaded in 2,207 ms. The nine generated inputs at two levels include corrections, repetitions and mixed Urdu/English. Short Urdu worsened at both levels. No conversational evidence. Small samples make tails unstable.

### Forward recognition

Small → Turbo on identical PCM, alternating order. WER and CER are edit counts over reference units. Flags are utterances with at least one automatic cue discrepancy. B gives recognition blanks and T gives missing first translations. Milliseconds cover recognition and the first translation without speech. MiB is the largest post-request process RSS sample within each cell with **both** models resident. Transient peaks and separate GPU allocations may be missed.

| Set | Source | n | WER | CER | Flags | B | T | p50/p95 ms | MiB |
|---|---|---:|---|---|---|---|---|---|---|
| dev | en | 10 | 22/217→14/217 | 38/1230→27/1230 | 2→1 | 0→0 | 0→0 | 1706/2419→1710/2652 | 4059→3609 |
| dev | ur | 9 | 85/186→53/186 | 155/889→86/889 | 2→1 | 0→0 | 0→0 | 2241/2861→2123/2302 | 3464→3464 |
| dev | vi | 10 | 81/273→42/273 | 162/1227→100/1227 | 3→3 | 0→0 | 1→0 | 2034/3555→1839/2113 | 3464→3464 |
| normal | en | 5 | 5/25→3/25 | 13/126→11/126 | 2→1 | 0→0 | 1→1 | 884/2882→1278/1712 | 3396→3396 |
| normal | es | 1 | 1/6→1/6 | 5/32→5/32 | 0→0 | 0→0 | 0→0 | 942/942→1216/1216 | 3394→3394 |
| normal | fr | 1 | 7/7→5/7 | 20/35→15/35 | 1→1 | 0→0 | 0→0 | 994/994→1224/1224 | 3395→3395 |
| normal | ur | 2 | 6/9→8/9 | 21/39→27/39 | 0→0 | 0→0 | 0→0 | 933/959→1260/1294 | 3396→3396 |
| quiet | en | 5 | 8/25→6/25 | 19/126→16/126 | 2→2 | 0→0 | 0→0 | 869/926→1307/1351 | 3396→3396 |
| quiet | es | 1 | 1/6→1/6 | 5/32→5/32 | 0→0 | 0→0 | 0→0 | 903/903→1271/1271 | 3394→3394 |
| quiet | fr | 1 | 7/7→6/7 | 21/35→19/35 | 1→1 | 0→0 | 0→0 | 945/945→1237/1237 | 3395→3395 |
| quiet | ur | 2 | 8/9→10/9 | 25/39→31/39 | 0→0 | 0→0 | 0→0 | 959/1005→1184/1224 | 3396→3396 |

### Direct translation

Each cell gives chrF2 · blank/flag counts · translation p50/p95 ms, including retries. Same target reference per row. Reference and beam 2 use the correct input text. Small and Turbo use their own transcripts with the unchanged greedy translator. Fresh rows are text only.

| Set | Route | n | Reference | Small | Turbo | Beam 2 |
|---|---|---:|---|---|---|---|
| dev | en→ur | 10 | 42.28 · 0/1 · 527/881 | 39.71 · 0/2 · 474/1023 | 40.84 · 0/2 · 479/1029 | 43.98 · 0/1 · 712/1204 |
| dev | en→vi | 10 | 53.15 · 0/1 · 432/899 | 51.22 · 0/1 · 494/819 | 51.16 · 0/2 · 432/844 | 53.29 · 0/1 · 736/1251 |
| dev | ur→en | 9 | 45.76 · 0/6 · 333/420 | 31.13 · 0/7 · 311/529 | 41.04 · 0/8 · 369/2521 | 49.45 · 0/6 · 481/708 |
| dev | ur→vi | 9 | 39.84 · 0/1 · 346/550 | 27.64 · 0/3 · 383/586 | 35.59 · 0/2 · 336/546 | 42.87 · 0/1 · 450/726 |
| dev | vi→en | 10 | 55.93 · 0/8 · 400/575 | 42.13 · 0/9 · 429/598 | 48.84 · 0/8 · 396/572 | 56.89 · 0/8 · 532/746 |
| dev | vi→ur | 10 | 31.31 · 1/1 · 445/1949 | 25.36 · 1/3 · 466/1679 | 28.79 · 0/2 · 409/807 | 32.35 · 1/1 · 603/2361 |
| fresh | de→es | 4 | 68.31 · 0/3 · 183/326 | — | — | 64.51 · 0/3 · 273/291 |
| fresh | en→ur | 4 | 28.78 · 0/1 · 244/2999 | — | — | 25.38 · 0/1 · 283/341 |
| fresh | en→vi | 4 | 65.87 · 0/1 · 168/206 | — | — | 67.49 · 0/1 · 226/273 |
| fresh | es→fr | 4 | 53.23 · 0/4 · 185/217 | — | — | 54.02 · 0/4 · 238/298 |
| fresh | fr→de | 4 | 67.23 · 0/0 · 180/227 | — | — | 67.23 · 0/0 · 290/328 |
| fresh | ur→en | 4 | 43.52 · 0/2 · 158/172 | — | — | 52.13 · 0/2 · 193/320 |
| fresh | ur→vi | 4 | 30.53 · 0/1 · 154/158 | — | — | 40.83 · 0/1 · 209/247 |
| fresh | vi→en | 4 | 71.49 · 0/1 · 147/181 | — | — | 65.17 · 0/1 · 251/338 |
| fresh | vi→ur | 4 | 31.21 · 0/1 · 256/3031 | — | — | 30.70 · 1/1 · 302/569 |

The translator checks nonempty input, SentencePiece length, source tag, target prefix, output limit and embedded tags. It keeps each detected phrase intact with no bridge or guessed completion. The cap retry uses beam 2 with a four-gram repetition constraint. Sustained loops still fail visibly. The Vietnamese → Urdu blank persisted even on correct input. Recognition improvements alone cannot resolve that failure. English → Vietnamese slipped with Turbo. Urdu → English improved in chrF2 but had more flagged rows.

**Rejected wider initial search.** The isolated beam-2 experiment improved all six reused reference-input scores but introduced a new Urdu → English cue discrepancy. Four fresh authored examples per direction were reserved before testing. They cover corrections, amounts, decimal prices, units, times, names and repeated words. Wider search added a Vietnamese → Urdu blank and lost ground on English → Urdu, German → Spanish and Vietnamese → English. No production decoding change. Flags compare same-language references with output via numeric, name and other available cues. Capitalization, spelling and alternate translations can trigger them. They miss other errors. Neither flags nor reverse translations establish fidelity. The fresh references lack bilingual adjudication.

### Voice timing

Muted Chrome replay, eight identical generated inputs per level and arm, alternating eSpeak and neural, Small fixed. Targets had to match. Times include endpointing and run through AudioBuffer readiness. This estimates speech-end delay without physical playback, device latency or queued speech. Each run primed all six bindings separately.

| Run | Level | eSpeak p50/p95 ms | Neural p50/p95 ms | p95 gap ms |
|---|---|---:|---:|---:|
| Before | normal | 1490/1578 | 2263/2706 | 1128 |
| After 1 | normal | 1561/1627 | 2168/2472 | 846 |
| After 2 | normal | 1539/1633 | 2096/2477 | 844 |
| Before | quiet | 1508/1603 | 2203/2724 | 1121 |
| After 1 | quiet | 1521/1655 | 2068/2563 | 908 |
| After 2 | quiet | 1530/1700 | 2083/2606 | 907 |

**Missed the 300 ms target.** Workers already persist and serialize one full phrase. On three panel lengths twice each, Kitten phonemization took under 1 ms and conversion about 3–4 ms. Matcha conversion took about 0.1 ms. ONNX inference dominated. Five threads with the CPU arena beat three without it on those probes. One thread was slower. Arena alone had little speed effect. No pacing, sample rate, caching, endpoint, queue or echo guard change.

### Turbo in the app

The CLI harness starts the product on an ephemeral loopback port, loads the served page and language list, then records the actual decoder object and requested code on each call. It drives the worklet with a muted generated stream and replays 48 kHz frames through the served capture function. English, Urdu, Spanish and Vietnamese switched to Turbo. French and German stayed on Small. The audio check decoded the returned Urdu PCM with Small. The stream test verified distinct queued results and audio, a delayed stale check, Stop, quiet restart, text-only mode, swap, clear and denied permission. A simulated selected-model failure propagates without switching models.

Initially 27/28 generated requests returned audio. A Turbo English → French correction hit a translation loop. The first failed browser harness also waited indefinitely on stdin after reporting the error. It now exits on error and the diagnostic mode counts every missing readback before failing. The same final test passed all 28 buffers including that correction (3,813 ms) and observed 31 forward calls and one Small reverse call including the stream. All buffers matched PCM length and rate. Semantic completeness still requires listeners.

Final CLI startup through server creation 8,031 ms excluding imports. The first server phrase took 2,097 ms (ASR 1,325, translation 242, voice 528). Exclude the deliberately delayed stream and four outside-selection controls from paired warm timings.

Each cell is p50/p95 in ms except speech duration in seconds. Voice includes worker communication. Other covers browser input conversion, loopback, JSON and scheduling. Transfer is the response resource timing within that interval. The same voices and translation model were selected. Different transcripts can change output length.

| Level | Model | n | Endpoint | ASR | MT | Voice | Server | Other | Transfer | Decode | Speech s | End to ready |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Normal | Small | 6 | 600/600 | 814/926 | 142/176 | 516/620 | 1486/1637 | 14/16 | 0.40/0.47 | 0.25/0.57 | 2.20/2.82 | 2102/2237 |
| Normal | Turbo | 6 | 600/600 | 1256/1660 | 162/976 | 522/702 | 2032/2957 | 15/17 | 0.30/0.40 | 0.20/0.30 | 2.38/2.87 | 2637/3574 |
| Quiet | Small | 6 | 570/600 | 799/903 | 149/167 | 539/599 | 1496/1542 | 14/16 | 0.35/0.40 | 0.15/0.45 | 2.32/2.82 | 2050/2112 |
| Quiet | Turbo | 6 | 570/600 | 1243/1378 | 163/201 | 531/811 | 1933/2314 | 14/16 | 0.35/0.47 | 0.15/0.20 | 2.33/3.60 | 2498/2837 |

Blocking repeated four-grams on a retry (beams 1, 2 and 4) removed the obvious loop but lost a name in all three French outputs. Vietnamese → Urdu retries from both reference and Small inputs showed number discrepancies. Reject this workaround. Retain visible failure over a potentially misleading spoken answer.

**Kept a limited recovery for rejected loops.** In 13 diagnostic text corrections, three sustained loops prevented output. Blanket clause splitting changed a name in an otherwise non-looping Urdu case. Ordinary translations therefore bypass recovery entirely. For a rejected loop, require multiple complete sentences, at most four clauses, no recognized quantities and distinct noninitial capitalized words in separate clauses. Reuse the same direct model once per part without recursive retries. Check spellings in order, detected negation and numbers, cancellation, missing output and loops. Return only a complete result. This deliberately declines uncheckable spellings, including transliteration and scripts without case. Title case and cue checks cannot prove meaning.

Two English → French corrections went from two blanks to zero (chrF2 0 → 66.77, additional 234 and 211 ms). One Spanish → French correction went from blank to 53.26 (+253 ms). Both names and a negative marker survived in all three. French phrasing was awkward. These are diagnostic examples with authored references after diagnosis, without independent fidelity ratings. The main translation table predates this isolated recovery. Remove the recovery call and reject loops directly to revert it.

### Matched speech and private review

Alternated old and new worker order on 20 identical texts per binding. First is the first call per language. Warm figures cover the remaining 19. Kitten shares a persistent worker across five languages. RSS is the maximum sampled after rendering in that language, excluding the app and other workers.

| Language | Before first · p50/p95 ms | After first · p50/p95 ms | Worker MiB before → after | Median speech s |
|---|---:|---:|---:|---:|
| en | 518 · 639/833 | 401 · 485/624 | 704 → 453 | 1.96 |
| ur | 553 · 444/623 | 415 · 317/452 | 362 → 306 | 1.82 |
| es | 710 · 744/845 | 581 · 569/653 | 658 → 453 | 2.41 |
| fr | 815 · 765/901 | 602 · 592/683 | 872 → 453 | 2.15 |
| de | 858 · 863/1030 | 659 · 664/896 | 649 → 453 | 2.85 |
| hi | 749 · 833/1032 | 584 · 640/920 | 679 → 453 | 2.41 |

All 120 pairs had equal sample counts and no full-scale rails. Waveforms can vary between worker instances. A fresh timestamped set compares eSpeak with the new neural renders at matched RMS. No listener responses were provided. For **each** of en, ur, es, fr, de and hi, 0 of 3 fluent volunteers and 0 of 60 judgments received. Disagreement and preference are unknown. Require at least 70% preference including ties in the denominator, no new critical reversals or missing speech and the latency target. Keep QnVoice research-only pending speaker clearance. Separate bilingual sheets cover five routes with four text items each.

Small re-recognized both neural renders against the intended text, independently of translation. Each row covers 20 utterances. First and last count mismatches after normalization. Cue checks are incomplete across languages and these are machine diagnostics.

| Voice | Word edits before → after | Flagged | Name flags | Number flags | First | Last | Blank checks |
|---|---:|---:|---:|---:|---:|---:|---:|
| en | 8 → 8 | 1 → 1 | 1 → 1 | 0 → 0 | 1 → 1 | 2 → 2 | 0 → 0 |
| ur | 44 → 48 | 4 → 4 | 0 → 0 | 4 → 4 | 3 → 3 | 6 → 6 | 0 → 0 |
| es | 14 → 14 | 6 → 6 | 6 → 6 | 0 → 0 | 2 → 2 | 1 → 1 | 0 → 0 |
| fr | 22 → 22 | 6 → 6 | 3 → 3 | 2 → 2 | 4 → 4 | 2 → 2 | 0 → 0 |
| de | 15 → 11 | 2 → 1 | 0 → 0 | 1 → 1 | 9 → 6 | 1 → 0 | 0 → 0 |
| hi | 61 → 61 | 4 → 4 | 0 → 0 | 4 → 4 | 10 → 10 | 7 → 6 | 1 → 1 |

Overall 164 → 164 edits over 549 words. No new per-item cue flags. One Hindi check was blank with nonempty audio on both arms. Urdu worsened in this unseeded sample. Matcha uses RandomNormalLike. In a separate paired control with `onnxruntime.set_seed(20261227)` before worker initialization, 17/20 Urdu clips were byte-identical and the maximum difference anywhere was one PCM16 count. This supports keeping the speed change while leaving production randomness untouched. Naturalness remains unknown.

Muted offline verification loaded metadata for 240/240 paused, manual clips. All 120 reveals started hidden. Checked the language panels, separate bilingual section, empty JSON export and zero external requests. No votes entered.

### Validation commands

Run serially. `--quality` runs the full Turbo study and adds the matched translation controls. The browser and listening studies also need the ignored reviewer fixtures (reserved text panel, Vietnamese fixture, six-language scripts and earlier eSpeak panel).

```sh
.venv/bin/python -m pip check
PYTHONPATH=private/neural/runtime .venv/bin/python -m pip check
.venv/bin/python -m v2v.assets check
.venv/bin/python -m v2v.upgrade check
.venv/bin/python -m v2v.neural_assets kitten urdu turbo
.venv/bin/python -m pytest -q
.venv/bin/python -m pytest -q integrations/asr_real.py integrations/mt_real.py integrations/tts_real.py integrations/cascade_real.py integrations/meaning_real.py integrations/native_real.py integrations/neural_real.py
.venv/bin/python -m integrations.turbo_study
.venv/bin/python -m integrations.turbo_study --quality
.venv/bin/python -m integrations.mic_browser
.venv/bin/python -m integrations.mic_browser --native
.venv/bin/python -m integrations.neural_browser
.venv/bin/python -m integrations.turbo_browser
.venv/bin/python -m integrations.listening_pack
.venv/bin/python -m v2v.verify_conversation --only historical
.venv/bin/python -m v2v.verify_conversation --only report
```

Dependency and asset checks passed. The baseline had 351 unit tests. Final runs passed 373 unit tests (including simulated route and failure checks), 17 real integrations, muted default, native, neural and Turbo browser checks, the historical Phase 17 verification and all 17 Phase 18 journals. No skipped tests in these runs. Checked the following invalid CLI combinations separately. Each exited with status 2 as expected.

```sh
.venv/bin/python -m v2v.product --replay --turbo-for en
.venv/bin/python -m v2v.product --turbo-for en-US
.venv/bin/python -m v2v.product --neural-voice ur=hi-IN/Priya
```

### Final verification · 2026-12-28 UTC

The final full study reproduced all recognition edit counts and all 12 development chrF2 scores above. The one change to the earlier forward table was normal generated English on Turbo. Missing translations fell from 1/5 to 0/5 after loop recovery. In this repeat that cell took 1,523/2,022 ms with sampled RSS 3,769 MiB. Rechecked the running preview on 8830 with generated English input. Urdu and Spanish returned PCM and Small reverse checks. The server rejected the unsupported regional input and handled silence without speech.
