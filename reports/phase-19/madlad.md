# Phase 19 · Local translator comparison

2026-12-30 UTC · Baseline `68040020dd91100359eb8aa9bdfe2eaaa1a20708`. This experiment changes the direct text translation stage. It cannot repair misrecognized speech. The microphone app retains its existing default.

## Assets and routing

The approved [Nextcloud INT8 conversion](https://huggingface.co/Nextcloud-AI/madlad400-3b-mt-ct2-int8/tree/aa32bbdeba7880eff2096ec044cb155a340a9400) of [Google MADLAD-400 3B MT](https://huggingface.co/google/madlad400-3b-mt) uses the existing local CTranslate2 and SentencePiece packages. Four files total 2,960,113,496 bytes. The [pinned manifest](../../v2v/neural_assets.json) records the exact revision, lengths and upstream hashes. Verification runs before loading. No model code is downloaded or executed. The model files stay under ignored storage.

The microphone option `--madlad-for` takes a comma-separated list of exact source:target directions supported by the installed registry and model tags. It leaves other routes with M2M100 and same-language requests with transcription. An explicit selection failure produces an error. The reverse check stays on M2M100 and cannot replace the selected forward translation. The local language inventory exposes `madladRoutes` and translated responses identify their engine. Omit the option to restore the prior configuration.

## Method

Use identical source and target text pairs for each engine. No English pivot. Compare the direct output before speech and before the optional reverse check. Keep blanks in chrF2. Count automatic cue differences against the reference separately from conflicts detected between the source and translated text. A cue difference can reflect an acceptable paraphrase. An unflagged result can still change meaning.

- Short panel · Four previously used authored items per direction, including corrections and numbers.
- Development · All ten development transcripts per available direction, including the transcript of one recording too long for the microphone. No official test data. These are clean transcripts, not live recognizer outputs.
- Dialogue · Six new authored conversational examples per direction prepared before running MADLAD. The same meanings recur across languages. References have no independent bilingual review.

For the optional preview, prefer directions where scores improve on both short and dialogue panels, with no additional missing outputs. Check development results when available, latency and observed meaning errors before choosing. Keep other directions available for explicit comparisons. These small samples cannot justify changing all defaults.

## Reproduction

Use the verified local environment. The approved download command for a missing cache is `.venv/bin/python -m v2v.neural_assets --fetch madlad`. No network is needed for the following checks. The two local panels are ignored. The dialogue panel is specific to this review and is not included in a public clone. Use the existing development split only.

```sh
.venv/bin/python -m v2v.neural_assets madlad
.venv/bin/python -m pytest -q
.venv/bin/python -m pytest -q integrations/asr_real.py integrations/mt_real.py integrations/tts_real.py integrations/cascade_real.py integrations/meaning_real.py integrations/native_real.py integrations/neural_real.py integrations/fidelity_real.py
.venv/bin/python -m pytest -q integrations/madlad_real.py
.venv/bin/python -m v2v.verify_conversation --only historical
.venv/bin/python -m v2v.verify_conversation --only report
.venv/bin/python -m integrations.madlad_study m2m100
.venv/bin/python -m integrations.madlad_study m2m100 --dialogue
.venv/bin/python -m integrations.madlad_study madlad
.venv/bin/python -m integrations.madlad_study madlad --dialogue
```

## Direct results

Each arrow compares M2M100 with MADLAD. Higher chrF2 is better. Median and p95 measure translation only, including tokenization, with one request at a time. The first request includes first-use effects. Groups contain only 4–10 items. Quantiles are descriptive, not sustained performance guarantees. Both engines use the CPU. Different runs can see different machine load.

| Panel | Route | n | chrF2 | Blank | Reference flags | Conflicts | Median ms | p95 ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| short | en → ur | 4 | 28.78 → 54.67 | 0 → 0 | 1 → 1 | 0 → 0 | 214 → 963 | 3111 → 1074 |
| short | ur → en | 4 | 43.52 → 65.87 | 0 → 0 | 2 → 3 | 0 → 0 | 140 → 746 | 166 → 757 |
| short | es → fr | 4 | 53.23 → 63.56 | 0 → 0 | 4 → 3 | 0 → 0 | 176 → 1013 | 243 → 1093 |
| short | fr → de | 4 | 67.23 → 74.46 | 0 → 0 | 0 → 0 | 0 → 0 | 186 → 967 | 247 → 1153 |
| short | de → es | 4 | 68.31 → 93.15 | 0 → 0 | 3 → 1 | 0 → 0 | 174 → 971 | 227 → 1055 |
| short | en → vi | 4 | 65.87 → 62.49 | 0 → 0 | 1 → 1 | 0 → 0 | 161 → 888 | 173 → 990 |
| short | vi → en | 4 | 71.49 → 72.91 | 0 → 0 | 1 → 1 | 0 → 0 | 151 → 778 | 192 → 858 |
| short | ur → vi | 4 | 30.53 → 59.62 | 0 → 0 | 1 → 2 | 0 → 1 | 143 → 882 | 172 → 1021 |
| short | vi → ur | 4 | 31.21 → 35.87 | 0 → 0 | 1 → 2 | 1 → 1 | 203 → 934 | 3325 → 1034 |
| dev | ur → en | 10 | 44.12 → 63.25 | 0 → 0 | 7 → 5 | 1 → 1 | 384 → 1660 | 541 → 2390 |
| dev | vi → ur | 10 | 31.31 → 37.34 | 1 → 0 | 1 → 3 | 0 → 1 | 465 → 2239 | 2120 → 3327 |
| dev | vi → en | 10 | 55.93 → 66.05 | 0 → 0 | 8 → 6 | 1 → 0 | 408 → 1861 | 600 → 2763 |
| dev | ur → vi | 10 | 38.2 → 52.6 | 0 → 0 | 1 → 2 | 1 → 1 | 418 → 2046 | 703 → 3206 |
| dev | en → vi | 10 | 53.15 → 61.47 | 0 → 0 | 1 → 0 | 2 → 2 | 519 → 2434 | 898 → 4138 |
| dev | en → ur | 10 | 42.28 → 40.64 | 0 → 0 | 1 → 0 | 2 → 3 | 639 → 2048 | 1024 → 3917 |
| dialogue | en → ur | 6 | 51.65 → 55.84 | 0 → 0 | 0 → 0 | 0 → 0 | 247 → 797 | 273 → 1012 |
| dialogue | ur → en | 6 | 52.25 → 76.19 | 0 → 0 | 2 → 1 | 1 → 1 | 170 → 521 | 184 → 899 |
| dialogue | es → fr | 6 | 56.22 → 59.89 | 0 → 0 | 1 → 0 | 0 → 1 | 229 → 749 | 280 → 959 |
| dialogue | fr → de | 6 | 48.65 → 72.47 | 0 → 0 | 1 → 1 | 1 → 1 | 195 → 721 | 211 → 894 |
| dialogue | de → es | 6 | 55.71 → 58.96 | 0 → 0 | 2 → 2 | 0 → 0 | 202 → 685 | 224 → 886 |
| dialogue | en → vi | 6 | 67.51 → 59.01 | 0 → 0 | 1 → 1 | 1 → 1 | 194 → 728 | 230 → 955 |
| dialogue | vi → en | 6 | 81.03 → 73.63 | 0 → 0 | 0 → 0 | 1 → 1 | 169 → 537 | 252 → 1170 |
| dialogue | ur → vi | 6 | 41.17 → 52.62 | 0 → 0 | 1 → 1 | 2 → 2 | 169 → 646 | 212 → 866 |
| dialogue | vi → ur | 6 | 49.21 → 39.53 | 0 → 0 | 0 → 0 | 2 → 1 | 235 → 714 | 265 → 870 |

## Selected comparison preview

Six directions improved on both the short and dialogue panels. The preview selects those six. It includes English → Urdu for conversational comparison despite the lower longer-text score (42.28 → 40.64) and one more source conflict there. Urdu → English improved on all three panels. English → Vietnamese, Vietnamese → English and Vietnamese → Urdu stay on M2M100 in this preview because MADLAD lost ground on fresh dialogue. Other directions are unmeasured.

The 150 paired text cases yielded one blank with M2M100 and none with MADLAD. Reference cue flags totaled 41 → 36. Source conflicts totaled 16 → 18. These are distinct heuristics. MADLAD was slower on every panel and direction by median translation time. The nine dialogue medians ranged from 169–247 ms with M2M100 and 521–797 ms with MADLAD. MADLAD verification and loading took 2.76–2.84 s in addition to baseline app initialization. Keep the faster baseline available.

```sh
.venv/bin/python -m v2v.product --port 8850 --turbo-for ur,en,vi,es,de --neural-voice ur=matcha,en=en-US/Eleanor,es=es-ES/Lucia,fr=fr-FR/Camille,de=de-DE/Lena,hi=hi-IN/Priya --mac-voice ar=ar-001,vi=vi-VN --madlad-for en:ur,ur:en,es:fr,fr:de,de:es,ur:vi
```

Use the [prior preview](README.md) on port 8840 as the control. On the candidate, a generated English train announcement retained the day and time in Urdu and returned audio. A generated Spanish negative instruction retained the purchase verb in French. The synthetic Urdu weather clip still prompted a repeat. Two other generated Urdu clips produced incorrect transcripts followed by incorrect English speech. One name in a German-to-French control changed spelling. The outputs need fluent listener review. The Urdu voice remains restricted to research pending speaker clearance.

## Verification

442 unit tests, 19 existing real integrations and two additional MADLAD integrations passed. The new tests verified direct local inference, rejection of invalid inputs and muted Chrome end to end on a selected English → Urdu path and an English → Spanish M2M100 control. Historical Phase 17 verification and 17 Phase 18 journals passed. No physical microphone or audible playback. The command for a direct model hash check is included above.

## Recorded speech cross-check

The control and candidate servers also received identical local development audio in alternating order via `/phrase`, with readback disabled. These are the existing linked development recordings, not new conversational samples. Select English ↔ Urdu records from `v2v.live.dev("speech_translation")`, keep 3,200–240,000 samples above the 0.003 peak floor, convert to mono PCM16 at 16 kHz and compare each response with the corresponding reference. One long Urdu recording was excluded. The workspace-only reproduction command with both previews running is `PYTHONPATH=. .venv/bin/python private/madlad/paired.py`. No original audio or transcripts are in Git.

| Direction | n | chrF2 | Median request time | Warnings | Blanks |
|---|---:|---:|---:|---:|---:|
| Urdu → English | 9 | 41.04 → 55.62 | 1.98 → 3.20 s | 0 → 0 | 0 → 0 |
| English → Urdu | 10 | 40.84 → 38.15 | 1.71 → 3.13 s | 1 → 2 | 0 → 0 |

Both servers returned identical source transcripts for every pair. Request times include recognition and translation but exclude browser endpoint detection, voice generation and playback. The strongest evidence here favors MADLAD for Urdu → English. For English → Urdu, keep M2M100 for general use and use the alternate preview for short-phrase comparisons only. The short-text improvement did not transfer to these recordings.
