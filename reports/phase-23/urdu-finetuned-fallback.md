# Phase 23 — Urdu fine-tuned fallback

## Change

When Turbo is selected for Urdu and returns an empty low-confidence transcript,
the microphone route now tries the opt-in converted Urdu checkpoint first. If
that is unavailable or empty, it retains the existing Small fallback. Normal
Turbo requests, English recognition, translation and voice defaults are
unchanged.

The response labels the path as `urdu-finetuned-fallback` or `small-fallback`
for local diagnostics. The fine-tuned model is still opt-in through
`--urdu-model`; no weights are committed.

## Verification

- Focused microphone tests: **33 passed**
- Full unit suite: **446 passed**
- Added regression coverage proving the fine-tuned fallback is preferred and
  Small remains the second fallback.
- No physical microphone was activated by automation.

## Test command

```sh
.venv/bin/python -m v2v.product \
  --port 8891 --turbo-for en,ur \
  --urdu-model private/phase-20/ct2-urdu-small
```

This is a controlled fallback experiment. It does not claim that every Urdu
phrase is better with the fine-tuned checkpoint; fresh consented microphone
evaluation remains the promotion gate.
