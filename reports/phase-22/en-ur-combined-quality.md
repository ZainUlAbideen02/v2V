# Phase 22 — English ↔ Urdu combined quality benchmark

## Scope and limitation

This phase measured the existing direct translation engines on the local
development panel used by the Phase 19 comparison. It is a diagnostic panel,
not the planned 500-sentence independent human evaluation set. No microphone
recordings, product defaults or cloud APIs were used.

The Urdu speech route tested separately in Phase 21 remains the current
configuration: Turbo for English input and the opt-in fine-tuned Urdu model for
Urdu input.

## Direct translation results

The table below reports chrF2, blank outputs, heuristic reference-cue flags,
source/target conflict flags, and translation-only latency for ten development
examples in each direction.

| Engine | Direction | n | chrF2 | Blank | Cue flags | Conflicts | Median ms | p95 ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| M2M100 | English → Urdu | 10 | **42.28** | 0 | 0 | 2 | 446 | 871 |
| MADLAD | English → Urdu | 10 | 40.64 | 0 | 0 | 3 | 1,863 | 3,600 |
| M2M100 | Urdu → English | 10 | 44.12 | 0 | 7 | 1 | 350 | 497 |
| MADLAD | Urdu → English | 10 | **63.25** | 0 | 5 | 1 | 1,544 | 2,227 |

These numbers are directional diagnostics, not a production-quality claim.
MADLAD is slower and its English→Urdu score is slightly lower on this panel;
its Urdu→English score is much higher. Therefore there is no evidence to
replace M2M100 globally. A future route-specific preview may trial MADLAD for
Urdu→English only, but it must first pass a larger independent bilingual set
and microphone end-to-end checks.

## Promotion decision

**No global translation promotion.** Keep M2M100 as the default for both
directions. Keep the improved speech route opt-in and unchanged. The combined
pipeline still needs a fresh human-checked English↔Urdu set and real
microphone measurements before any direction-specific engine is promoted.

## Next gate

Create a private, consented 500-sentence evaluation set with balanced
English→Urdu and Urdu→English examples covering conversation, names, numbers,
dates, currency, negation, corrections and code-switching. Use two fluent
bilingual reviewers for adequacy and meaning, then compare M2M100 and MADLAD
on those exact references. Keep speaker/audio tests separate from text-only
translation tests.

## Reproduction

```sh
.venv/bin/python -m integrations.madlad_study m2m100
.venv/bin/python -m integrations.madlad_study madlad
.venv/bin/python -m pytest -q
```

The full unit suite remains green at 445 tests. Raw private logs remain under
`private/phase-22/` and are ignored by Git.
