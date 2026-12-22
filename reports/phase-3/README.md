# Phase 3 · Recognition

Exploratory development only. [Measurements](RESULTS.md) · [Aggregate JSON](summary.json) · [Selection and licensing](MODELS.md) · [Environment and routes](../COMPONENTS.md)

## Reproduce

```zsh
.venv/bin/python -m pip check
.venv/bin/python -m pytest -q
.venv/bin/python -m pytest -q integrations/asr_real.py
.venv/bin/python -m v2v.lab asr demo
.venv/bin/python -m v2v.lab asr quick
.venv/bin/python -m v2v.lab asr full
.venv/bin/python -m v2v.lab asr verify
```

Use demo with --source auto for the separate detection probe. For an owned mono PCM16 WAV under private/ use --wav followed by its relative name and --source followed by an exact supported recognition code. A five-second microphone adapter requires deliberate --mic and --source selection and device permission. It was never invoked here. The callback uses a bounded nonblocking queue and fails on loss. It does no file or inference work. Normal demos print counts only.

[Whisper's language tokens](https://github.com/openai/whisper/blob/main/whisper/tokenizer.py) represent input languages. This model exposes 99. Availability is not an accuracy claim. No external text hints, translation task, network decoding, speaker inference, or test-split model calls. The independent Phase 2 decision froze the content-disjoint text pilot and allowed only exploratory use of development speech.

## Design and clocks

Read float32 mono at 16 kHz after checking the pinned manifest, source and decoded checksums. No cleanup or resampling on the pilot. For 48 kHz capture a 193-tap causal Blackman-windowed sinc filter at 7.3 kHz precedes decimation by three. Keep phase across calls. Delay is 96 input samples (2 ms). Preserve short blocks. The clock stays at the input rate, with no extension for filter tail. Other rates are unsupported.

The detector tests RMS every 20 ms with up to 300 ms pre-roll, onset 0.0004, release 0.00016 and 700 ms hangover. Below 0.004 onset also requires a 1.7-fold rise over the minimum of the latest 15 frames. The first trial's fixed 0.004 onset left eight streaming finals empty despite nonempty full-clip hypotheses. A private initial report and traces were retained. Low-level steady noise, a short onset, silence and an interruption with inserted silence are separate artificial checks. They do not represent arbitrary room noise.

The adapter uses CPU FP32 with four intra-op threads, one worker, greedy decoding, 80 Slaney log-mel bands, 400-sample Hann windows, 160-sample hop and 30-second zero padding. One zero-signal warmup follows the separately timed model check/load. Auto detection uses a 0.35 probability floor and returns undetermined below it. No intra-utterance language switch detector. The decoder has a 320-token limit. A difficult segment can hit it.

Whisper repeats inference on available prefixes at 2 or 4 seconds of new samples. Maximum window 24 seconds, up to 0.5 seconds overlap. A short matching boundary at rollover can be ambiguous, including genuine repetitions. The comparison baseline decodes the entire dev recording once. Two successive matching grapheme prefixes permit ASR stabilization. Rewinds preserve the earlier stability boundary and log a conflict. Final recognition text is the decoder's actual result, even on conflict. These hypotheses are never authorization for speech. No reliable word timestamps are available.

For speed, ordinary paired dev trials replay offline. Their event times measure processing since replay start, separately from the sample time. Aggregated WER uses whitespace tokens. CER uses Unicode code points including spaces. Both use NFC, case folding and whitespace collapse, retaining punctuation and diacritics. The fractions use summed Levenshtein edits over summed reference lengths and can exceed one. RTF divides repeated decoding time by source duration. First stable includes finals. Partial survival requires an exact prefix of that segment's final. Finalization measures the flush path. Endpoint lag is available only for paced playback.

The paced fixture concatenates all ten English dev recordings in manifest order without inserting gaps, retaining sample boundaries privately. A separate deadline thread releases frames only at their end times. Queue capacity is 150 frames. Drops and frames more than 5 ms late are counted. A discontinuity fails closed. Backlog measures maximum dequeue delay from original deadline. Only this exercise supports wall-clock statements. It is one stitched read-speech stream.

## Findings · 2026-12-22 UTC

86 ordinary tests and one opt-in Whisper test passed, zero failures or skips. Quick ran 16 cases. Full ran 125, covering 30 dev clips (280.12 s) under four conditions plus five fixtures. The new gate reduced empty streaming finals from eight to zero. Neither silence nor low-level noise produced text. Auto detected the expected tag on 22/30, including only 2/10 Urdu samples. Three auto outputs were empty. Forced 2 s and 4 s strides each gave WER 58.68% and CER 28.06%. Whole-clip WER was 58.12%. The shorter stride raised compute RTF from 0.0800 to 0.1266. Respectively 22/116 and 8/50 full partial strings survived exactly for 2 s and 4 s.

On the 82.12 s paced stream all 35 nonempty partials appeared before the end, 15 survived exactly and 17 events conflicted with prior stability. First partial at 2.135 s, first stable at 6.169 s. Maximum backlog 460 ms, 23 queued frames, 131 releases over 5 ms late, zero drops and zero frames pending after drain. End lag 454 ms. Do not treat these unstable outputs or the high Urdu and Vietnamese error rates as reliable speech. Next, compare stronger recognition and stability methods under a separately approved protocol. Independent review pending.
