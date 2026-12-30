# Phase 26 · Quality pipeline architecture

## Implemented

Added `v2v.quality_pipeline`, a model-agnostic quality layer with:

- candidate records and engine provenance;
- conservative Urdu/English text normalization for voice output;
- safety checks for empty output, repeated generation, negation, numbers and
  dates using the existing fidelity checks;
- glossary scoring that rewards an already-correct candidate but never performs
  blind replacement;
- explicit safe/unsafe decisions and reasons;
- an opt-in microphone integration (`--quality-pipeline`).

The historical microphone path remains unchanged unless that flag is supplied.
This prevents an unbenchmarked policy from silently changing live behavior.

## Verification

```sh
.venv/bin/python -m pytest -q
```

Result: 458 tests passed. The pipeline itself is tested for Urdu punctuation,
negation safety, empty candidates, glossary behavior and opt-in application
activation.

## What is deliberately not claimed

This is the architecture seam, not a model-quality result. It currently receives
one candidate from the microphone path. Multi-engine candidate generation,
confidence calibration and reranking require the Phase 25 reviewed benchmark.
No recognizer was fine-tuned and no default model changed.

## Next implementation slice

Run M2M100, MADLAD and any locally verified NLLB candidate on identical reviewed
rows, attach their confidence/latency metadata, then connect those candidates to
this selector. Promote only after the 1,000-row two-way gate passes.
