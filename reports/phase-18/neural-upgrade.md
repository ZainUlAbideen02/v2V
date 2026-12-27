# Phase 18 · Neural speech trial · 2026-12-27 UTC

This branch starts at [independent review](voice-research.md) commit `6ab943e`. Keep Small, direct M2M100 and eSpeak NG as defaults. The preview selects exact output bindings. The microphone interface, listening controls, quiet capture and replay remain separate from the experiment. No human preference ratings, physical playback or microphone use. No official test split.

## Local preview

Run one server per port. The baseline is available by dropping both voice options. Use the existing microphone controls deliberately. The active checkbox shows the selected voice. Stop releases capture and cancels playback. Reverse checking remains optional and uses Small on the exact returned waveform in this preview.

```sh
.venv/bin/python -m v2v.product --port 8820 --neural-voice ur=matcha,en=en-US/Eleanor,es=es-ES/Lucia,fr=fr-FR/Camille,de=de-DE/Lena,hi=hi-IN/Priya --mac-voice ar=ar-001,vi=vi-VN
.venv/bin/python -m v2v.product --port 8821
```

The regional arguments select pronunciation profiles explicitly. Kitten's published packs carry language codes only. The locale is a frontend selection, with speaker accent unverified. No regional target is collapsed to a generic language. Unbound targets retain existing eSpeak or text-only coverage. A failed selected voice yields text and a warning. No provider substitution. The app keeps no new speech history.

## Assets and boundaries

Owner approved both groups. [Asset pins](../../v2v/neural_assets.json) contain revisions, exact sizes and upstream content hashes. Verify local files on startup. Only the explicit preparation command fetches. The isolated [wheel pins](../../requirements/neural.txt) share NumPy and packaging with the project. Runtime speech workers load local paths only and deny Python socket connects and DNS lookups. This check does not audit every OS or native-library operation.

* [QnVoice Urdu Matcha](https://huggingface.co/CholoAsis/qnvoice-urdu-matcha-tts/tree/9bb9af55cb2988e1faf8ff219246e22331d79fee) uses 129,971,822 bytes including notices, vocabulary, acoustic model and matching HiFi-GAN. [Reference preprocessing](https://github.com/ceasis/hf-urdu-text-to-speech-model) normalizes Unicode and expands decimal digits individually. Refuse unknown vocabulary, blank output and oversize content. Split on sentence boundaries and word-wrap at 100 characters, with 200 ms pauses. Apache-2.0 acoustic derivative and MIT vocoder. The release flags unresolved dataset and speaker rights. Local research only, no commercial distribution.
* [KittenTTS 2 Mini](https://huggingface.co/KittenML/kitten-tts-2-mini/tree/8e89ae2a718ee4bb893c67d67657e520e6112faf) uses 111,751,343 bytes including INT8 ONNX, five packs and a US pronunciation dictionary. The configuration declares 118 voices across da, de, en, es, fi, fr, hi, it, ja, ko, nl, pt, ru, sv, sw and tr. Five packs installed with 49 speaker entries. One explicit speaker tested per pack. List declared and prepared voices with `.venv/bin/python -m v2v.neural`. Urdu, Arabic and Vietnamese are absent. The [upstream runtime](https://github.com/KittenML/KittenTTS) informed the length-indexed style and duration handling. This adapter uses local CMU entries and verified eSpeak NG IPA with stress and phoneme folding. It does not replicate the full Misaki/BART frontend. Unsupported symbols, scripts or token lengths may yield text only. Model license Apache-2.0. Review voice, lexicon and eSpeak rights separately before any packaging.
* [Whisper large-v3 Turbo conversion](https://huggingface.co/mobiuslabsgmbh/faster-whisper-large-v3-turbo/tree/0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf) uses 1,621,665,983 bytes, MIT. The existing CTranslate2 4.9.4 runtime avoids an additional [WhisperKit](https://github.com/argmaxinc/argmax-oss-swift) build. [Whisper](https://github.com/openai/whisper) transcription uses 128 Slaney bands, model-specific byte vocabulary checked against its tokenizer and explicit language, transcribe and no-timestamps tokens. No reference or previous phrase prompts.
* Both [English to Indic](https://huggingface.co/ai4bharat/indictrans2-en-indic-dist-200M) and [Indic to English](https://huggingface.co/ai4bharat/indictrans2-indic-en-dist-200M) were gated. No confirmed access, terms acceptance, downloads or [IndicTrans2](https://github.com/AI4Bharat/IndicTrans2) scores. Prioritize a separate authorized direct urd_Arab and eng_Latn study. Do not infer performance from the reference-input control.

## Synthesis and verification

ONNX Runtime 1.32.0 CPU, three intra-op threads, one reusable child per backend under the server's one-phrase lock. A disconnected client or ten-second response timeout discards the worker. The next request starts a fresh one. Input is bounded to 400 characters per neural request and 510 IDs for Kitten. Existing conversion rejects silence, applies bounded gain and converts 24 kHz Kitten output with anti-alias filtering. QnVoice is already at 22,050 Hz. Browser and checker share mono PCM16 with existing 45-second output and 25-second check limits.

The [reviewer controls](voice-research.md) reproduced 22/217 English and 85/186 Urdu recorded word edits. On the same transcripts eSpeak gave 17 and 159 edits, Mac English gave 7. The previous seven-language control reproduced 71 versus 34 edits over 127 words. Browser p50/p95 from request to AudioBuffer with first uses measured 983/1,024 ms for eSpeak and 1,119/1,844 ms for compact Mac. Separate runs, no end-of-speech delay included.

Twenty fresh synthetic scripts per language plus three Mac comparisons per Kitten locale. No synthetic scripts, recorded transcripts, audio or raw logs in Git. The player randomly orders each pair, matches RMS with peak headroom, requires manual Play and reveals text and labels on demand. A separate section compares original and expanded times, decimal quantities and prices. Expansions remain outside the product. The private word view highlights exact differences, including punctuation, on the original unmatched-level outputs.

Both neural workers loaded in 1,096 ms together. Sampled worker RSS was 334 MiB for Urdu and 778 MiB for Kitten. Warm figures exclude the first phrase per locale. The 120 eSpeak outputs totaled 202.37 seconds versus 237.95 seconds for 100 Kitten and 38.08 seconds for 20 Urdu clips. No missing synthesis or PCM rail samples on this panel. Longer output increases the time capture pauses for readback. No listener preference or clinical intelligibility inference follows from re-recognition.

All arrows below compare eSpeak to the indicated neural voice. Small was fixed. Edits retain punctuation and include blanks. Flags indicate possible critical differences under the existing heuristics. Language coverage is uneven. Counts cannot establish actual reversals.

| Output | Word edits / words | Character edits / characters | Flagged phrases | Empty checks | Neural first ms | Warm p50 / p95 ms |
|---|---|---|---|---|---|---|
| en | 9 → 8 / 88 | 34 → 27 / 456 | 2 → 1 | 0 → 0 | 522 | 636 / 751 |
| es | 35 → 15 / 88 | 94 → 29 / 483 | 8 → 4 | 0 → 0 | 808 | 711 / 852 |
| fr | 82 → 22 / 95 | 260 → 42 / 489 | 15 → 6 | 0 → 0 | 760 | 732 / 832 |
| de | 30 → 12 / 91 | 90 → 57 / 481 | 2 → 1 | 0 → 0 | 754 | 822 / 942 |
| hi | 85 → 59 / 90 | 260 → 109 / 422 | 2 → 4 | 3 → 1 | 723 | 776 / 991 |
| ur | 86 → 50 / 97 | 197 → 102 / 426 | 5 → 4 | 1 → 1 | 562 | 444 / 633 |

In total 327 → 166 edits across 549 words. Warm eSpeak median / p95 was 1.35 / 1.89 ms, Kitten 746 / 918 ms, QnVoice 444 / 633 ms. Across the 20 Urdu replies a price unit and a decimal were unclear in automated checks and a room number was digit-by-digit. An English name had an alternate spelling. First and last plain word mismatches on Urdu fell from 17 / 14 to 4 / 5. These are diagnostic differences, not confirmed missing words or listener judgments. Hindi had more cue flags. Short repetitions were deliberately included, and full-phrase comparisons alone cannot rule out repeated or truncated endings.

The proposed screening gate remains open. Twenty new paired sentences per language are ready, with zero humans scored so far. Count preferences over all votes including ties, require at least 70% across three fluent raters per language, no new critical reversals or missing speech and warm p95 within 300 ms. Do not promote from these measurements alone.

## Muted Chrome and latency

Paired synthetic frames went through actual capture logic with accelerated 20 ms frames at 48 kHz. Alternating order, eight requests per arm per level, direct en→ur, ur→en, es→fr, fr→es, es→de and en→hi. Each server exposed its own active voice label. The test required that label, the response ID for each selected voice, matching translations and nonempty samples constructed by the page's voiceBuffer. All 32 requests passed. External browser page requests were blocked and counted, with none observed. Actual speaker output was bypassed. Separate microphone regressions exercise queueing, Stop, swap, echo guard, voice off and stale checks with muted generated audio.

End-of-speech to buffer readiness adds the capture endpoint delay in frames to wall time from submission through AudioBuffer construction. The endpoint estimate starts at the last frame above 0.3% of peak. It excludes physical device delays, queueing and audible playback. Models were initialized and one synthesis per candidate language warmed before timing. Small samples, no latency guarantee.

| Generated input | eSpeak p50 / p95 ms | Neural p50 / p95 ms | Extra p95 ms |
|---|---:|---:|---:|
| Normal | 1,538 / 1,849 | 2,277 / 2,850 | 1,001 |
| Quiet, 0.006 peak | 1,527 / 1,659 | 2,267 / 2,717 | 1,059 |

Both exceeded the proposed 300 ms tolerance.

## Forward Whisper large-v3 Turbo comparison

Turbo ran via the existing CTranslate2 4.9.4 Apple Metal (MPS) backend (`float16`, load 2,279 ms, peak RSS 3,834 MiB) with 128 Slaney mel bands, checked byte vocabulary, explicit language/transcribe/no-timestamps tokens and no prompting. A forced 224-token prefix probe returned 0 characters (2.12 s), confirming the completion guard rejects overflow. Keep Small as the default; enable Turbo explicitly with `--turbo-for ur,en` (omitting `--turbo-for` rolls back to Small). The generated-voice checker stayed fixed on Small.

All arrows compare Small greedy (fixed) to Turbo greedy on identical audio with unchanged M2M100 translation:

| Dev speech | Word edits / words (plain) | Char edits / chars (plain) | Flagged | First / last | p50 / p95 ms |
|---|---|---|---|---|---|
| en (n=10) | 22 → 14 / 217 (19 → 8) | 38 → 27 / 1,230 (31 → 19) | 2 → 1 | 0 / 0 → 0 / 0 | 1,610 / 2,293 → 1,993 / 2,436 |
| ur (n=9) | 85 → 53 / 186 (72 → 38) | 155 → 86 / 889 (134 → 64) | 2 → 1 | 5 / 2 → 3 / 0 | 2,194 / 2,985 → 1,945 / 2,452 |
| vi (n=10) | 81 → 42 / 273 (66 → 35) | 162 → 100 / 1,227 (145 → 88) | 3 → 3 | 2 / 8 → 1 / 5 | 2,191 / 3,691 → 2,090 / 2,310 |

Combined development word edits dropped from `188 → 109` out of `676` (`27.81% → 16.12%`). Zero blank transcripts in either arm; Vietnamese→Urdu `mt_blank` fell from `1 → 0`.

On the small synthetic eSpeak fixtures (normal / quiet at 0.006 peak), Turbo improved English (`5 → 3` / `8 → 6` of 25 words) and French (`7 → 5` / `7 → 6` of 7 words), tied Spanish (`1 → 1` of 6 words), and regressed on synthetic Urdu (`6 → 8` / `8 → 10` of 9 words).

Downstream M2M100 chrF2 (Small → Turbo):

| Route | Small chrF2 | Turbo chrF2 | Δ |
|---|---:|---:|---:|
| en → ur | 39.71 | 40.84 | +1.13 |
| en → vi | 51.22 | 51.16 | −0.06 |
| ur → en | 31.13 | 41.04 | +9.91 |
| ur → vi | 27.64 | 35.59 | +7.95 |
| vi → en | 42.13 | 48.84 | +6.71 |
| vi → ur | 25.36 | 28.79 | +3.43 |

## Reviewer controls with neural voices

Running `integrations.voice_diagnosis en ur --neural-voice ur=matcha,en=en-US/Eleanor` and `integrations.voice_control ur en --neural-voice ur=matcha,en=en-US/Eleanor` with Small fixed:

| Control | Word edits / words | Char edits / chars | Empty |
|---|---:|---:|---:|
| ur recorded | 85 / 186 | 155 / 889 | 0 |
| ur eSpeak NG | 159 / 186 | 405 / 889 | 1 |
| ur QnVoice · Urdu Matcha | 63 / 186 | 100 / 889 | 0 |
| en recorded | 22 / 217 | 38 / 1,230 | 0 |
| en eSpeak NG | 17 / 217 | 36 / 1,230 | 0 |
| en KittenTTS 2 Mini · Eleanor (en-US) | 5 / 217 | 10 / 1,230 | 0 |

Directional diagnosis: `en → ur` (n=10) ASR `22/217`, chrF2 speech/ref `39.71 / 42.28`, voice round trip against written target `67/262` (`88/1,197` chars, `0` empty), forward p50/p95 `3,734 / 6,495 ms`. `ur → en` (n=9, 1 excluded) ASR `85/186`, chrF2 speech/ref `31.13 / 45.76`, voice round trip against written target `12/174` (`15/874` chars, `0` empty), forward p50/p95 `3,626 / 5,216 ms`.

## Verification

* `pip check` passed in both `.venv` and `PYTHONPATH=private/neural/runtime`.
* `.venv/bin/python -m pytest -q tests` — `343 passed in 9.65s` (note: pass `tests` to avoid collecting `private/neural/runtime/onnxruntime/transformers/bert_perf_test.py`). Updated `tests/test_neural.py` to match the space-separated digit expansion produced by `urdu_parts`.
* Real model integrations (`asr_real`, `mt_real`, `tts_real`, `cascade_real`, `meaning_real`, `native_real`, `neural_real`) — `17 passed in 46.81s`.
* Muted Chrome suites (`integrations.mic_browser` and `--native`) — both passed.
* `.venv/bin/python -m v2v.verify_conversation --only report` — `17 journals` verified, delivery withheld.
* Loopback preview `http://127.0.0.1:8820` served `mic.js`, exposed all eight expected `voiceLabels`, and passed generated `/phrase` + `/check` for Urdu (`6.12 s` PCM, `heard=True`, `back=True`) and Spanish (`3.55 s` PCM, `heard=True`, `back=True`).
* Rollback: omit `--neural-voice` (and `--mac-voice`) for eSpeak NG; omit `--turbo-for` for Small.

## Independent review and reproduction

2026-12-27 UTC · Reviewed `8d3e9184b037b36db7b722b7797b8d0c40691de4` on the prepared Mac. The running preview on port 8820 exposes the six neural and two macOS voice labels above. Its launch arguments select Small. To evaluate Turbo in a separate session, use a free port and add `--turbo-for ur,en` for those spoken languages. Other inputs and the reverse check retain Small.

- Reran the paired recognition study on 29 eligible development recordings in three languages. Small made 188 word edits and Turbo made 109 across 676 words (27.81% → 16.12%). All six translation scores above reproduced to two decimals. The nine-word synthetic Urdu sample regressed at normal level (6 → 8 edits) and quiet level (8 → 10). This leaves conversational performance open.
- Rescored saved transcripts for 120 paired examples in six languages. Word edits against the scripts matched the report, 327 with eSpeak and 166 with neural speech across 549 reference words. No clips were regenerated for this check. Hindi cue flags rose from two to four. A human listening assessment remains open.
- Muted Chrome rerun with generated input and Small fixed, eight pairs per level. All translated texts matched between voice choices. At normal level, median time from speech end to a ready audio buffer rose from 1.55 to 2.27 seconds, with p95 rising from 1.62 to 2.84 seconds. At quiet level the medians were 1.53 and 2.30 seconds, with p95 of 1.66 and 2.82 seconds. The added delay exceeds the 300 ms target. No physical microphone or playback.
- After cleanup the default suite passed 351 tests including seven moved legacy tests and one dependency digest regression. Explicit real-model runs passed all 17 checks. Phase 17 verification and 17 historical Phase 18 journals passed. Model and dependency checks passed. Preserve the original evidence above for its measured revision.

Run from the project root with the local models, test fixtures, private panel and journals available. The browser and Turbo comparisons are separate runs.

```sh
.venv/bin/python -m pip check
PYTHONPATH=private/neural/runtime .venv/bin/python -m pip check
.venv/bin/python -m v2v.assets check
.venv/bin/python -m v2v.upgrade check
.venv/bin/python -m pytest -q
.venv/bin/python -m pytest -q integrations/asr_real.py integrations/mt_real.py integrations/tts_real.py integrations/cascade_real.py integrations/meaning_real.py integrations/native_real.py integrations/neural_real.py
.venv/bin/python -m integrations.neural_browser
.venv/bin/python -m integrations.turbo_study
.venv/bin/python -m v2v.verify_conversation --only historical
.venv/bin/python -m v2v.verify_conversation --only report
.venv/bin/python -m legacy.replay
```
