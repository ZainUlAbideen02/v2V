# Can vocabulary hints improve recognition? · 2026-12-23 UTC

## Decision

Keep the normal microphone app unchanged. The first local experiment improved target spelling recall at the expense of total accuracy. A conservative alternative matched baseline on the same artificial examples. Neither candidate has demonstrated a net improvement. Never apply unconfirmed context to live readback.

## Plan and work performed

1. **Done.** Compare the same Whisper Small model on identical waveforms, with and without vocabulary hints. Experiments use the existing local CTranslate2 adapter, no installation, audio uploads or changes to the weights.
2. **Done.** Evaluate irrelevant hints, count false insertions and test a conservative second pass. Run unit checks for critical edits, ambiguous spellings and request isolation.
3. **Next.** Evaluate a separate set of original, independently annotated conversations, including accents, similar names, corrections, quantities and late negation. Split by speaker and term family. Compare relevant context, missing context and misleading context. Use only separately authorized material. Do not train on the pilot or its private traces.
4. **Before enabling.** Require higher target recall on unseen speech without more overall errors, wrong names or critical reversals. Measure median and p95 on matched hardware under consistent load. Check translated meaning independently with fluent reviewers. Keep any useful vocabulary optional, local and scoped to the active language. Preserve the existing experience when empty.

## What inspired this

Wispr describes [context-aware recognition in Canto-2](https://wisprflow.ai/canto-2) and its [approach to multiple languages](https://wisprflow.ai/research/supporting-languages). Its internal tests concern its own models and data. This small local experiment uses the [Whisper prompt technique used by faster-whisper](https://github.com/SYSTRAN/faster-whisper/blob/master/faster_whisper/transcribe.py). It does not use Wispr code, training data, weights or APIs. No screen reading or personal history collection.

## Reproduction

From the project root, with the existing verified Small checkpoint and development data, run each command separately.

    .venv/bin/python -m pytest -q
    .venv/bin/python -m integrations.vocabulary_study
    .venv/bin/python -m integrations.vocabulary_study --dev

The full test suite passed 260 tests. The generated set uses 16 original English and Spanish sentences spoken by the local formant engine, with eight target terms and eight other sentences. All conditions use whole-utterance recognition with a fixed language. Each language has a four-term list used on every sentence. Counts are case-insensitive Unicode word edits excluding punctuation. Recovery means the target term appeared, regardless of the rest of the transcript. False terms count distinct vocabulary entries appearing without a match in the reference, per clip.

| Generated cases | Target terms recognized | False terms | Word edits / 75 |
|---|---:|---:|---:|
| Baseline | 3/8 | 0 | 23 |
| Hints on every request | 5/8 | 1 | 27 |
| Guarded second pass | 3/8 | 0 | 23 |

In a synthetic negative control the plain output correctly retained Jane, while hints changed it to Zain. The guarded variant only considers one unambiguous near spelling with a matching initial and one character edit, then requires a new decode to agree without changing other text. It was designed after observing the first results, so this is a regression test, not independent validation. Exact matching can exclude valid alternatives and cannot establish meaning.

The separate 30-clip FLEURS dev control tested unrelated technical vocabulary on actual read speech across the three available pilot languages. Baseline recorded 175/718 word edits (24.37%). Hints recorded 181/718 (25.21%). Neither produced an exact unspoken dictionary term. There were no positive target opportunities in this control. The guarded variant was only evaluated on generated speech. These scores differ in tokenization and decoding protocol from the earlier incremental WER scores. Some CPU workloads overlapped, so no speed improvement is claimed. No translation, spoken output quality or physical microphone assessment here.
