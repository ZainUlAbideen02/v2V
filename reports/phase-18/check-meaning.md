# Check meaning · 2026-12-23 UTC

Local microphone app at base `406dc3e508c4f6e88b23c87458ae8d08e829642f` plus this branch. Separate from silent replay. Independent review pending.

## Behavior and limits

The previous page showed the forward result only. The new button sends one immutable result from this tab to `/check` on demand. No second pass on normal speech. A fresh target-language recognition receives the returned mono PCM16 converted from 22,050 to 16,000 Hz with a 97-tap windowed sinc filter. No transcript or vocabulary prompt. The direct reverse model sees that fresh transcript. No pivot, replay or microphone access. Matching tags skip translation. The estimate covers generated audio only. It cannot establish what a listener understood.

Missing voice, missing target recognition, undecodable audio and clips over 25 seconds get an explained text fallback. A missing or failed reverse direction offers manual comparison. Cues compare the two texts within each language after inference. Digit and time patterns, small word lists and capitalization heuristics miss changes and produce false alarms. Number words, names and dates have limited English, French and Spanish coverage. Negation also has a few German and Urdu forms. No confidence score.

Stop releases capture and keeps the current result. New output, restart, route changes, clear and page exit discard it. Separate request slots let speech proceed while a check runs. Checks defer if translation is active. An already running native model call may still occupy a worker after browser cancellation or delay incoming speech. The tab times out after 30 seconds. No persistent app history. Explicit copy uses the system clipboard, which can outlive the page. The optional Google link carries no content. Pasting into Google shares the pasted text.

## Installed inventory versus probes

84 spoken inputs for translation, 100 translation targets, 70 with local voice assets and 66 with both voice and target recognition. The four voiced targets without target recognition are ga, gd, or and tn. The remaining 30 translation targets lack an exact voice. All current cross-language pairs have a direct reverse text direction. No new cross-language pair.

15 additional same-language inputs bring the spoken selector to 99. Nine have local voices. In one generated probe per language, all nine produced PCM. Assamese, Basque, Māori, Maltese, Turkmen and Tatar produced a second transcript. Hawaiian, Latin and Telugu fell back to text. Initial word edits were high, including complete mismatches. These are experimental. Tibetan, Faroese, Norwegian Nynorsk, Sanskrit, Shona and Tajik lack a matching local voice and had no speech probe.

The [Whisper tokenizer](https://raw.githubusercontent.com/openai/whisper/main/whisper/tokenizer.py) uses jw for Javanese. The [M2M100 model card](https://huggingface.co/facebook/m2m100_418M) uses jv and encodes Northern Sotho as ns. The registry preserves jv and now presents Northern Sotho using [nso](https://www.loc.gov/standards/iso639-2/php/code_list.php). A real English to nso call returned text. No quality claim. To add a first Basque translation direction, a compact single-pair option is [OPUS-MT eu to en](https://huggingface.co/Helsinki-NLP/opus-mt-eu-en), Apache 2.0, [299 MB for one weight file plus tokenizer and configuration](https://huggingface.co/Helsinki-NLP/opus-mt-eu-en/tree/main). It would need approval, a compatible adapter and separate reverse support. No download or install.

## Measurements

Ten original synthetic phrases covered en→es (twice), en→ur, ur→en, en→fr, es→fr, fr→es, de→fr, es→de and fr→de. All ten produced audio and nonempty reverse results. Warm server p50/p95 was 865/936 ms for normal interpretation and 930/1191 ms additional for checking. These exclude capture, network, browser and playback. Initial recognition made 17 word edits in 59 words. A meeting probe surfaced a possible added time qualifier. A French train probe had seven word edits at the first step, including changed numeric and date cues. Its reverse check did not flag those initial changes.

Paired Small study on the approved development split only. Nine Urdu and ten each English and Vietnamese recordings met the 0.2–15 second microphone limits. One Urdu recording was too long. Identical PCM16, gain, translation retry and reference pairs, alternating decode order. WER and CER use NFC, case folding and collapsed whitespace with punctuation retained. Corpus chrF2 scores both linked directions per recording against 58 references. Latency includes the first forward direction with speech requested. Small samples and synthetic inputs limit generalization.

| Source | Small decoder | WER | CER | chrF2 | p50 / p95 ms |
|---|---|---:|---:|---:|---:|
| All | Greedy | 27.81% | 10.61% | 36.98 | 1887 / 3058 |
| All | Beam two | 27.22% | 10.43% | 37.40 | 2842 / 4512 |
| English | Greedy | 10.14% | 3.09% | 45.65 | 1589 / 2276 |
| English | Beam two | 10.14% | 3.09% | 45.65 | 2163 / 3101 |
| Urdu | Greedy | 45.70% | 17.44% | 29.40 | 2264 / 2853 |
| Urdu | Beam two | 46.77% | 18.11% | 30.69 | 3360 / 4512 |
| Vietnamese | Greedy | 29.67% | 13.20% | 34.23 | 2183 / 3921 |
| Vietnamese | Beam two | 27.47% | 12.22% | 34.37 | 2990 / 4299 |

Greedy and beam two produced 188 and 184 word edits out of 676. No blank recognition. One blank Vietnamese-source translation with greedy, none with beam two. Possible critical cue changes against initial references occurred on 7 and 6 recordings. These are approximate flags. The first run overlapped some other tests and gave 2015/3414 and 3002/4704 ms overall. The table uses the repeat without competing model tests. Scores agreed. A ten-recording Vietnamese improvement with a small chrF2 change and higher latency was insufficient for a language-specific default.

On ten generated phrases scaled to 0.006 peak, both decoders made 16/59 word edits and one critical cue mismatch, with no blanks. A separate fresh synthesis run gave 17 edits each. The quiet test uses clean attenuation with the usual gain, without room noise.

In eight generated English and Spanish two-turn sessions, using only the prior recognized turn as context raised word edits from 12 to 13 out of 32. Exact key terms missed rose from 4 to 5, including checks on repetition, polarity, corrections and names. Literal spelling may count a digit rendering as a miss. Neither arm inserted a monitored rejected alternative. Neither had blanks. Keep the existing decoder and no automatic context. Earlier [broad-hint failures](vocabulary.md) remain relevant.

## Reproduction

```sh
.venv/bin/python -m pip check
.venv/bin/python -m pytest -q
.venv/bin/python -m pytest -q integrations/asr_real.py integrations/mt_real.py integrations/tts_real.py integrations/cascade_real.py integrations/meaning_real.py
.venv/bin/python -m integrations.mic_browser
.venv/bin/python -m integrations.meaning_study
.venv/bin/python -m v2v.verify_conversation --only report
.venv/bin/python -m v2v.product
```

Muted Chrome used generated in-memory English input, a delayed first request and a controlled stale reply. It checked phone and desktop width, two ordered Urdu outputs, Stop then check in English, no extra capture or playback, repeated clicks, copy with a stub clipboard, text fallback, swap, clear, denial and zero external page requests. The link was inspected without visiting it. For 24 alternating five-second synthetic buffers, browser preparation fell from 13.6/14.2 to 0.2/0.3 ms p50/p95 with identical samples, including a fallback equivalence check. This isolates buffer preparation from inference.

Controlled tests cover concurrent requests in both orders, bounds, silence, incorrect initial recognition and changed quantities or polarity. A real deliberately mismatched fixture followed the generated audio over the written target. No physical device, listening review, training, official test split or external deployment.
