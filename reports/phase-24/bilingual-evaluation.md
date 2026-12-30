# Phase 24 · English↔Urdu bilingual evaluation scaffold

## Outcome

This phase adds a private manifest and a reproducible M2M100 evaluator for the
two priority directions. It does not change the application default, download
data, or claim human accuracy. Existing local examples are explicitly marked
`pending` and are diagnostic only.

The initial manifest contains 20 deduplicated rows (10 English→Urdu and 10
Urdu→English). The target is 500 rows, split evenly by direction, with two
independent bilingual reviews and adjudication before a row can be used as
promotion evidence. The manifest records critical categories such as negation,
names/places, numbers/dates/currency, corrections and code-switching.

## Diagnostic baseline (not a promotion result)

Using the installed M2M100 model on those 20 local rows:

| Direction | Rows | chrF2 | Meaning flags | Conflicts | p50 latency |
|---|---:|---:|---:|---:|---:|
| English → Urdu | 10 | 42.28 | 1 | 0 | 181.57 ms |
| Urdu → English | 10 | 48.77 | 4 | 1 | 124.84 ms |

These references are not independently reviewed; they must not be used to
select or promote a model. The evaluator reports `promotion_evidence: false`.

## Reproduction

```sh
.venv/bin/python -m training.build_en_ur_eval_manifest
.venv/bin/python -m training.evaluate_en_ur_translation --include-automatic \
  --output private/phase-24/diagnostic-m2m100.json
.venv/bin/python -m pytest -q tests/test_phase24_eval.py
```

After bilingual reviewers fill the private manifest with `reference_status` set
to `human_reviewed`, run the evaluator without `--include-automatic`. It will
remain a diagnostic until at least 500 reviewed rows are present. Private
manifests and results stay ignored and are not committed.

## Decision

Keep M2M100 as the application default. Do not replace it with MADLAD or tune a
recognizer from this small, unreviewed panel. The next valid investment is
collecting and reviewing the held-out bilingual set, then comparing candidate
models on the same rows.
