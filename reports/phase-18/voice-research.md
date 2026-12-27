# Independent voice review and local model shortlist · 2026-12-27 UTC

**Decision.** Test a neural Urdu output voice and a stronger multilingual input recognizer independently. Keep the current engines as controls. No product defaults changed. The candidates below were researched, not installed or benchmarked here.

## What is actually running

Reviewed `8caaca2d23fa08e83b9684f172f06f16128da3dd`. The old server lacked the new voice labels. The comparison server matched the checked-out JS. Its /languages response bound English, Spanish, French, German, Hindi, Arabic and Vietnamese to regional Mac voices. Of 70 spoken translation targets, 63 still used eSpeak NG, including Urdu. The normal startup command uses eSpeak for every spoken route. The Swift helper selects compact voices only. No enhanced or premium profiles appeared among the eligible standard Apple identifiers checked locally.

For any complaint, check the label beside the speech checkbox. Compare the source transcript with the intended request, the written translation with a bilingual reference, and only then the generated speech with the written translation. A voice can faithfully read a mistake.

## Evidence on the current build

The dependency check, 339 ordinary tests, 15 real integrations including native cancellation, a muted Chrome run with the native option and 17 historical journals passed. No physical capture, playback, human quality assessment or official test data. All benchmarks were local. The study used the existing development split and generated material.

### Seven-language output check

Whisper Small transcribed generated speech with no text hints. Two fixed scripts per language, same text on both engines. The current rerun reproduced the earlier totals. These counts include spelling, punctuation, number formatting and recognizer failures. They cannot measure naturalness.

| Output | Reference words | eSpeak edits | Mac compact edits |
|---|---:|---:|---:|
| Arabic | 16 | 15 | 5 |
| English | 17 | 2 | 2 |
| French | 16 | 6 | 4 |
| German | 19 | 2 | 3 |
| Hindi | 17 | 14 | 11 |
| Spanish | 18 | 8 | 6 |
| Vietnamese | 24 | 24 | 3 |
| Total | 127 | 71 | 34 |

Vietnamese and Arabic account for 31 of the 37 fewer edits. The aggregate hides the English tie and German regression. There were no rail samples in the 28 buffers. No conclusion about device acoustics follows. Across nine paired browser requests the median / p95 to construct the playback buffer was 944 / 1,019 ms for eSpeak versus 1,058 / 1,756 ms for macOS. These times include first uses and exclude capture, endpoint detection and audible playback.

### Direction matters

| Input → output | Eligible dev clips | Input edits / words | Translation chrF2 from speech | From reference text | Re-recognized output edits / words |
|---|---:|---:|---:|---:|---:|
| English → Urdu, eSpeak | 10 | 22 / 217 | 39.71 | 42.28 | 229 / 262 |
| Urdu → English, Mac en-GB | 9 | 85 / 186 | 31.13 | 45.76 | 11 / 174 |

One Urdu recording exceeded 15 seconds. Both routes delivered text and PCM for every eligible clip. The Urdu audio check returned no transcript twice. Blanks count as deletions. Listen() uses the same recognizer that struggles on recorded Urdu. The very high output edit count cannot be attributed entirely to synthesis. No percentage here represents words understood by a human. chrF2 measures reference overlap, with higher better. The reference diagnostic substitutes the human transcript only at translation input, applies the same loop guard, and bypasses speech recognition. The 14.63-point difference for Urdu input suggests meaningful room to improve recognition. It does not predict any new model's gain.

### Same sentences without translation

For each original development recording, synthesize its reference transcript directly with the installed voice. Apply the same gain rule and source-language Whisper Small decoding to the recorded and generated versions. This bypasses translation and leaves the recognition model fixed. Count missing output as deletions. Normalization preserves punctuation. One recording over 15 seconds was excluded.

| Language | Words | Recorded edits | eSpeak edits | Mac compact edits |
|---|---:|---:|---:|---:|
| Urdu | 186 | 85 | 159 (one empty) | No matching voice |
| English | 217 | 22 | 17 | 7 |

The Urdu gap persists without any translation step. It could reflect both speech quality and the recognizer's sensitivity to synthetic speech. These are nine Urdu and ten English read recordings with unverified speaker separation. The result supports an output trial, without establishing whether a human would prefer a particular voice.

## What to try, in order

1. **Neural voice trial.** Keep the returned PCM contract and the current page. Compare [QnVoice Urdu Matcha](https://github.com/ceasis/hf-urdu-text-to-speech-model) with eSpeak on Urdu script. The [two ONNX graphs](https://huggingface.co/CholoAsis/qnvoice-urdu-matcha-tts/tree/main) total about 130 MB and output 22.05 kHz mono, matching this app. The [authors](https://huggingface.co/CholoAsis/qnvoice-urdu-matcha-tts) flag outstanding dataset and speaker-rights review. Treat it as a research candidate only. The [Matcha paper](https://arxiv.org/abs/2309.03199) describes the architecture, without establishing Urdu quality here. For a separate Urdu comparison, [Indic-Speak](https://huggingface.co/bodhan-ai/indic-speak) lists two Urdu voices, Saba and Zaid. Its larger stack, custom terms and Mac feasibility require separate review.
2. **Other languages using the same runtime.** Compare [KittenTTS 2 Mini](https://huggingface.co/KittenML/kitten-tts-2-mini) INT8 with Mac compact and eSpeak on supported outputs. The 82.7 MB core excludes voice packs and language resources. Its 16 language codes overlap 16 existing spoken targets. It does not cover Urdu, Vietnamese or Arabic. Brazilian Portuguese requires an explicit locale choice. [Runtime notes](https://github.com/KittenML/KittenTTS/blob/main/docs/kitten-tts-2-tiny.md) document downloads on first use and eSpeak-based phonemization for many languages. The neural network generates the waveform. Pre-stage all dependencies after approval and prove offline cold startup. Use a tested 24 kHz conversion, fixed voice IDs and exact tags.
3. **Input recognition.** Compare Small with [Whisper large-v3 Turbo](https://github.com/openai/whisper) via [WhisperKit on Apple silicon](https://github.com/argmaxinc/argmax-oss-swift). Transcribe in the selected source language. Keep direct translation separate. A [published Urdu ASR comparison](https://aclanthology.org/2025.coling-main.397/) found different winners on read and conversational speech. It evaluated Whisper large, not this proposed Turbo stack. Compare accents, quiet speech, mixed scripts and code-switching with consented, independent speakers before promotion.
4. **Translation.** If good source transcripts still produce poor text, benchmark [IndicTrans2](https://github.com/AI4Bharat/IndicTrans2) for its supported directions, including Urdu in Perso-Arabic script. [English to Indic](https://huggingface.co/ai4bharat/indictrans2-en-indic-dist-200M) and [Indic to English](https://huggingface.co/ai4bharat/indictrans2-indic-en-dist-200M) are separate gated checkpoints. Keep the existing direct model for other directions. No implicit English pivot.

### Alternatives and tradeoffs

| Candidate | Why it is secondary |
|---|---|
| [VoxCPM2](https://huggingface.co/openbmb/VoxCPM2) | Useful comparison for Arabic and Vietnamese, among 30 declared languages. No Urdu. [Apple MLX build](https://huggingface.co/mlx-community/VoxCPM2-4bit) lists 2.30 GB for 4-bit. Check latency and voice consistency. The [paper](https://arxiv.org/abs/2606.06928) reports uneven intelligibility by language. |
| [Kokoro](https://huggingface.co/hexgrad/Kokoro-82M/blob/main/VOICES.md) | Useful English comparison. Limited coverage and explicit warnings about short replies. No Urdu. |
| [Qwen3-TTS](https://github.com/QwenLM/Qwen3-TTS) | Ten languages, no Urdu. The [paper](https://arxiv.org/abs/2601.15621) studies streaming. An early audio packet does not measure readiness in the current full-buffer browser app. |
| [Supertonic 3](https://huggingface.co/supertone-oss-archive/supertonic-3) | 31 languages with preset voices, no Urdu. The [source repository](https://github.com/supertone-oss-archive/supertonic) is archived. Budget for maintenance and review OpenRAIL terms. |
| [OmniVoice](https://huggingface.co/k2-fsa/OmniVoice) | Broad language claims. The pretrained weights are labeled noncommercial even though the code has a permissive license. Exclude from the paid-product shortlist under those terms. |

### How to choose a winner

[Urdu TTS research](https://arxiv.org/abs/2608.02235) reports substantial differences across domains and limitations of automated scores. [Multilingual robustness research](https://arxiv.org/abs/2609.11545) motivates testing numbers, names, punctuation and mixed scripts. A [Pakistani developer discussion](https://www.reddit.com/r/PakistaniDevs/comments/1s8g4mb/best_opensource_urdu_tts_for_naturalness_realtime/) describes issues with hum, latency and pronunciation. [Local model users](https://www.reddit.com/r/LocalLLaMA/comments/1u5svlh) disagree on the tradeoff between quality and speed. These are anecdotes. None of these sources ranks the models on this project.

* Use the same final text, equalized listening levels, randomized order and hidden engine names. Include short replies, names, prices, decimal quantities, times, negatives and corrections. Use held-aside original examples. Keep private data local. No voice cloning.
* First ask fluent listeners to write what they heard, without the script. Then reveal the text and rate naturalness. Record wrong meanings separately from preferences. Include the intended regional accent and both translation directions. Never silently replace Urdu with Hindi.
* Suggested screening gate per language: at least 20 new paired phrases, three fluent raters, at least 70% preference across all ratings including ties in the denominator, no new critical reversals, no new missing audio, and warm p95 browser readiness within 300 ms of the current route. Treat these as proposed pilot thresholds. Report cold start, peak memory and all failures separately.
* Preserve original written text. Evaluate unambiguous speech expansions separately, with agreement on intended pronunciation. A clock and a decimal written similarly can mean different things. Keep ambiguous strings intact. Check the exact returned audio and flag uncertainty.
* For each candidate obtain approval before downloads or installs, verify licenses, pin the specific model and dependencies, prevent runtime fetches and keep artifacts local. Benchmark one change at a time. Maintain the existing fallback and language selection. No release decision follows from this review.

## Reproduction

Run serially from the repo root using the verified environment, existing local development data and synthetic fixtures. Only the last two programs are new. The app code is identical to the reviewed build. The historical study creates a fresh private result directory. The two diagnostic programs only print aggregates.

```sh
.venv/bin/python -m pip check
.venv/bin/python -m pytest -q
.venv/bin/python -m pytest -q integrations/asr_real.py integrations/mt_real.py integrations/tts_real.py integrations/cascade_real.py integrations/meaning_real.py integrations/native_real.py
.venv/bin/python -m integrations.mic_browser --native
.venv/bin/python -m v2v.verify_conversation --only report
.venv/bin/python -m integrations.voice_study
.venv/bin/python -m integrations.voice_ready
.venv/bin/python -m integrations.voice_diagnosis en ur --mac-voice en=en-GB
.venv/bin/python -m integrations.voice_control ur en --mac-voice en=en-GB
```
