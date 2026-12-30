# Phase 25 · Urdu quality upgrade

## What is now built

This milestone turns the quality plan into a repeatable local workflow:

- `training.prepare_quality_benchmark` creates a 1,000-row private benchmark
  (500 per direction), with category-balanced reviewer slots. It carries the 20
  existing local examples and creates 980 explicitly unfilled slots; it never
  fabricates text or references.
- `training.validate_quality_benchmark` checks duplicate pairs, reviewer
  independence, adjudication and directional counts.
- `training.select_translation_engine` applies a conservative two-way gate to
  M2M100/MADLAD/NLLB result files. It requires 1,000 reviewed rows and rejects
  any candidate with meaning or conflict flags.
- `training.speech_collection_manifest` defines a consent-first 12-hour, 24-
  speaker Urdu collection plan with speaker-disjoint splits and seven difficult
  speech categories. It does not record audio or download a corpus.

## Current state

The generated private queue has 1,000 rows: 20 filled diagnostic examples and
980 unfilled reviewer slots. Human-reviewed rows: zero. The promotion gate is
therefore closed. The speech plan is `collection_not_started`.

This is intentional: automatic translations and private microphone traces are
not valid human references. No model was promoted and the application default
was not changed.

## Commands

```sh
.venv/bin/python -m training.prepare_quality_benchmark
.venv/bin/python -m training.validate_quality_benchmark private/phase-25/en-ur-benchmark.json
.venv/bin/python -m training.speech_collection_manifest
.venv/bin/python -m pytest -q tests/test_phase25_quality.py
```

After reviewers complete the private queue, run each candidate evaluator on the
same rows and apply the gate:

```sh
.venv/bin/python -m training.select_translation_engine \
  private/phase-25/m2m100.json private/phase-25/madlad.json \
  --reviewed-rows 1000
```

## Next work that requires people/data

1. Two independent Urdu-English reviewers fill the queue and adjudicate
   disagreements.
2. Record the consented speech plan locally, preserving speaker-disjoint splits.
3. Run recognition and translation candidates on the frozen test split.
4. Promote only a candidate that clears quality, meaning-safety and latency
   gates. Until then, keep M2M100 as the default.
