# Phase 5 · Committed text to PCM

Exploratory CPU component. [Measurements](RESULTS.md) · [Aggregates](summary.json) · [Setup](../COMPONENTS.md) · [Backend comparison](../phase-3/MODELS.md)

## Independent runs

Run at the repository root with the pinned local environment. The demo is independent of translation and uses a short original fixture. The benchmark additionally requires the matching private Phase 4 trace named by its summary. Check the assets, then run the commands below. No new packages or weights were needed for Phase 5.

```zsh
.venv/bin/python -m pip check
.venv/bin/python -m v2v.languages list
.venv/bin/python -m v2v.lab tts demo --target es
.venv/bin/python -m pytest -q integrations/tts_real.py
.venv/bin/python -m v2v.lab tts quick
.venv/bin/python -m v2v.lab tts full
.venv/bin/python -m v2v.lab tts verify
```

All defaults are silent. A demo prints the relative name of a private WAV. Only after deliberate listening consent, append `--play` to the demo command to play the finished original fixture. It does not expose translated material. This option was not tested. No microphone or speaker was opened.

## Engine and coverage · 2026-12-22 UTC

The [0.2.4 wheel](https://pypi.org/project/espeakng-loader/0.2.4/) provides the [MIT loader](https://raw.githubusercontent.com/thewh1teagle/espeakng-loader/main/LICENSE), [GPL engine](https://github.com/espeak-ng/espeak-ng/blob/1.52.0/COPYING), formant profiles, dictionaries and phonemizer. The installed wheel occupies about 20 MB. The measured 1.52.0 library and data digests are in [voice.py](../../v2v/voice.py). No separately sampled voices, cloned identities, downloads or additional voice terms accepted. Upstream [language definitions](https://github.com/espeak-ng/espeak-ng/blob/1.52.0/docs/languages.md) are distinct from installed assets. Language-specific redistribution terms remain unverified. Restrict to local evaluation pending rights review.

On this installation 141 tags were declared. Native selection alone succeeded even for fo, kaa and xex with missing dictionaries. Those three are now unavailable. The remaining 138 have local assets, including aliases. Only four were synthesized in the study. The engine checks the returned profile ID for every phrase. English uses gmw/en (British profile explicitly declaring en), Vietnamese aav/vi (Northern), Urdu inc/ur (marked testing), and Spanish roa/es (Spain). Spanish is unscored extra coverage. The demo fixture list does not constrain the adapter's language inventory.

The [native API](https://raw.githubusercontent.com/espeak-ng/espeak-ng/1.52.0/src/include/espeak-ng/speak_lib.h) takes complete UTF-8 phrases with NFC normalization. Audio arrives during synchronous synthesis through real PCM callbacks with a requested 40 ms buffer. Actual counts vary. No speech device, post-generation slicing or resampling. A single process-wide engine serializes calls. A worker passes copied mono signed little-endian 16-bit samples at 22,050 Hz into an eight-packet queue. A stalled consumer backpressures that worker. The request fails after 30 seconds without another packet. There is no hard kill for a hung native library. Stop flags and generation IDs isolate restarts.

Each stream accepts up to 256 complete committed spans, up to 4,096 characters per request and 240 seconds of generated audio. Reject unknown tags, duplicates, reversals and changed stream identity. Keep repeated text with distinct IDs. Do not split individual spans. In grouped mode join two complete phrases with one space or flush the single pending phrase on its 250 ms timer or FINISH. The caller must service the timer. The policy assumes upstream supplies safe boundaries. It cannot repair split names or prove meaning.

## Clocks and evaluation

All times are monotonic milliseconds from stream creation. Each original stream has four approved phrases 120 ms apart, including short speech, a repeated name, a corrected quantity and a longer question. FINISH is scheduled 100 ms after the last input. Compare individual and grouped requests with identical text per language. Separately check silence with an empty stream, cancel a long phrase mid-generation and replay 41 repeats of an original English phrase every 1.5 seconds. Only interruption and the minute exercise use wall-clock sink waits. The sink models consumption by sample counts, with an 80 ms startup threshold and 500 ms queue. Count source-scheduled pauses separately from underflows. The extra producer queue and pending text are outside this limit.

Replay all nonconflicting agreement and recognition-derived commits from the verified Phase 4 trace, retaining their measured availability and FINISH clocks. Exclude duplicate policy comparisons, pivots, scripted probes and five rows with no commit. Eight independent replay clocks share one engine. Inputs use real deadlines. The offline sink advances a virtual playout clock through backpressure and drain for replay and paired originals. Its pressure time is modeled. Only the paced exercise measures sustained behavior. No audio is actually heard.

First PCM starts at dispatch and ends at the first native buffer. First non-silent uses the first buffer containing absolute magnitude at least 328, about 1% of full scale. Lead time counts initial samples below that threshold, including the voice's own quiet onset. Playable means enough samples for startup. Startup from the first scheduled commit includes waiting to group, scheduling delays and time to both playable and non-silent buffers. Early compares this availability with input FINISH. RTF sums active generation intervals through each callback, excluding blocked queue writes, setup, trailing cleanup and sink waits, divided by generated duration. These short intervals are sensitive to Python and thread scheduling. Cold load includes asset verification. One warm-up, no random sampling or accelerator. Memory is a single RSS sample. The report gives linear percentiles across streams and per-stream callback interval summaries. Private WAVs contain generated samples, including discarded ones on interruption.

Verification matches the upstream trace digest, inputs, configuration and source. It reopens each WAV and checks PCM digest, offsets, format, sample counts, span order, timestamps, queue accounting, non-silence, aggregate metrics and regenerated tables. Raw evidence stays in ignored `private/phase-5/` and `private/phase-5/audio/`.

## Listening review

With consent, use fluent listeners for each profile. Collect independent verbatim transcriptions, mark missing words, repetitions, names, direction, polarity and corrected quantities, then compare phrasing, pronunciation, clipping and boundary artifacts blind to policy. Record uncertain judgments separately. No listeners, intelligibility ratings or MOS results are claimed.

## Findings · 2026-12-22 UTC

Full run 20261222T201152910389Z verified 125 WAVs and 27,648,577 samples with zero missing or repeated span IDs, rail-clipped samples or silent files. Load took 50.22 ms, warm-up 0.86 ms and RSS sampled 104.45 MiB. These checks cannot detect mispronunciation, semantic errors or every distortion.

- Both policies provided a usable buffer before FINISH on 4/4 original streams. Median startup from the first scheduled input was 0.88 ms individually and 124.91 ms grouped. The latter waits for another phrase. Median lead-in below threshold was 11.97 ms in both. Four examples per condition are too few to select a naturalness winner.
- Replayed 60 clean agreement and 55 recognition-derived commits, with 38 English, 39 Urdu and 38 Vietnamese outputs. No early usable buffers on these final-only inputs. First PCM p50/p95 was 1.55/5.78 ms, first non-silent 1.57/5.78 ms, first playable 2.11/6.67 ms and weighted synthesis RTF 0.0011. Generated 1,116.45 seconds in all. No inference about end-to-end latency.
- Paced generation produced 69.10 seconds of audio from 60 seconds of scheduled phrase arrivals. Queue high-water was 499.95 ms with zero underflow and zero pending on drain. Callback interval p95 reached 64.71 ms under pressure. Input processing fell up to 8.50 seconds behind. Fast synthesis cannot solve sustained excess audio duration. The current scheduler fails to keep up in this case.
- Interrupting after 13,240 submitted frames took 0.79 ms. The silent sink preserved 2,304 consumed frames, discarded 10,936 and left none pending. Frames still inside the producer were never submitted. Real integration checks also cancelled and restarted during generation. One exercise cannot establish a latency guarantee.

The quick run verified 15 records. All 128 ordinary tests and four real integrations passed, with no skips. The tests include artificial pressure, failure, stale generation and corrupted trace scenarios. Next require independent review of phrase boundaries, the accumulating text delay, safety and human listening before any integration.
