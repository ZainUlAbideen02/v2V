# Phase 21 — Urdu same-split benchmark and promotion gate

## Scope

This benchmark evaluates the same 1,290 unseen-speaker Urdu clips from the
Phase 20 `dev` manifest. All recognizers use the same references and audio.
No product default, microphone behavior or translation model was changed.

## Results

| Recognizer | WER | CER | Empty outputs | Latency p50 | Latency p95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Base Whisper Small | 44.97% | 18.03% | not recorded in the historical run | — | — |
| Urdu-finetuned Whisper Small | 36.74% | 13.40% | 0 in the recorded run | — | — |
| Whisper Large V3 Turbo | **31.93%** | 13.57% | **72 / 1,290 (5.58%)** | **1.17 s** | **1.41 s** |

The Turbo run was executed by `training/benchmark_urdu_same_split.py` and wrote
the private raw result to `private/phase-21/turbo-same-split.json`. The base and
fine-tuned results are the full 1,290-clip Phase 20 evidence on the same
speaker-disjoint manifest. Turbo reduces WER by 4.81 points versus the
fine-tuned Small checkpoint and by 13.04 points versus base Small. Its CER is
0.43 points higher than the fine-tuned checkpoint, so the WER advantage is not
an across-the-board character-level improvement.

## Gate decision

**Conditional pass; do not replace the default yet.** Turbo is the strongest
measured primary recognizer on this split and has acceptable local latency, but
5.58% empty outputs is too high for an unguarded user-facing route. The existing
repeat/fallback behavior should remain enabled. The fine-tuned checkpoint is
not promoted as the default because its WER is worse than Turbo on this split.

## Next controlled experiment

Run a second comparison in which Turbo's empty or low-confidence requests use
the converted Urdu-finetuned checkpoint before asking the speaker to repeat.
Measure the same WER, CER, empty-output rate and latency, and keep the route
opt-in until it is checked on fresh consented microphone recordings. This is a
fallback experiment, not a claim that the fine-tuned model is better overall.

## Reproduction

```sh
.venv/bin/python training/benchmark_urdu_same_split.py \
  --models turbo --output private/phase-21/turbo-same-split.json
.venv/bin/python -m pytest -q
```

The full unit suite passed 445 tests. The benchmark uses local ignored audio and
weights only; no raw speech or model files are committed.
