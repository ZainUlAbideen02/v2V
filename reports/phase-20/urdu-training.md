# Phase 20 — Urdu speaker-disjoint training

## Outcome

Collected a local, licensed Urdu speech corpus and completed one full training
epoch. Raw audio and model weights remain in ignored `private/phase-20/` storage;
they are not committed or published.

| Item | Measured result |
|---|---:|
| Source | Common Voice Corpus 22.0 Urdu mirror (CC0-1.0) |
| Downloaded audio | 8,612 clips / 10.08 hours |
| Training speakers | 80 |
| Held-out speakers | 27 |
| Training clips | 7,326 |
| Held-out clips | 1,290 |
| Model | `openai/whisper-small` multilingual checkpoint |
| Device | Apple MPS |
| Epochs | 1 |
| Optimizer steps | 916 |

The source train and dev speaker IDs were asserted disjoint before training.
The source is a public Common Voice release; Mozilla's dataset terms require
that users do not attempt to identify speakers. No speaker identity inference or
voice cloning was performed.

## Held-out recognition

The same 1,290 unseen-speaker clips and Urdu decoding settings were used for both
models:

| Model | WER | CER |
|---|---:|---:|
| Base Whisper Small | 44.97% | 18.03% |
| Urdu-finetuned Whisper Small | **36.74%** | **13.40%** |

That is an 8.23-point absolute WER reduction (18.3% relative) and a 4.63-point
absolute CER reduction (25.7% relative). This is a research result, not yet a
production promotion: the checkpoint has not been converted to the app's
CTranslate2 runtime, tested on live microphone audio, or evaluated against
Whisper Large V3 Turbo on the same split.

## Reproduction

```sh
.venv/bin/python training/build_urdu_manifest.py
HF_HUB_DISABLE_XET=1 .venv/bin/python training/train_whisper_lora.py \
  --model openai/whisper-small --epochs 1
HF_HUB_DISABLE_XET=1 .venv/bin/python training/evaluate_whisper.py \
  --model private/phase-20/whisper-urdu-finetuned --limit 1290
```

The training and evaluation code is committed on the dedicated
`phase-20/urdu-speaker-training` branch. The next gate is conversion and a
side-by-side microphone benchmark; the current app defaults remain unchanged.

## Conversion and application smoke test

The checkpoint was converted to a private CTranslate2 float16 directory. A
100-clip check through the converted Metal runtime measured WER 34.79% and CER
11.17%, matching the Transformers check on the same clips (WER 34.90%, CER
11.22%). The product now accepts an explicit `--urdu-model <directory>` option;
without it, all existing defaults remain unchanged.

A real held-out Urdu clip sent through the local microphone HTTP route returned a
non-empty transcript with `recognizer: "urdu-finetuned"` and no error. This is a
recorded-audio smoke test, not a physical microphone test; no device was
activated. The full unit suite passed 445 tests. The converted model remains
opt-in and has not replaced Turbo or the default Small model.
