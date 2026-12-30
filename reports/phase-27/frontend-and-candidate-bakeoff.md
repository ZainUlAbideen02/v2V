# Phase 27 · Real candidate path and focused frontend

## Implemented

- The microphone path now has a shared `translate_text` adapter. With
  `--quality-pipeline`, it runs the real local M2M100 candidate and an available
  MADLAD candidate for the requested direction, then passes both through the
  conservative selector. The selected engine is returned as provenance.
- The existing default remains compatible with the historical MADLAD opt-in;
  the two-engine bakeoff is explicit so it can be measured before promotion.
- Added a local `/text` endpoint for editing a recognized sentence and
  retranslating it without recording another audio clip.
- Added frontend actions for edit/retranslate, local-only correction saving,
  copying the translation and exporting a small JSON result.

## Run

```sh
.venv/bin/python -m v2v.product --quality-pipeline --madlad-for en:ur,ur:en --port 8892
```

Open `http://127.0.0.1:8892/`. This requires the already-installed local MADLAD
assets; if they are absent, M2M100 remains available.

## Verification

```sh
.venv/bin/python -m pytest -q
node --check v2v/web/mic.js
```

Result: 458 tests passed and the browser JavaScript parses successfully.

## Boundary

The frontend is intentionally focused on correction and verification rather
than adding a large product surface. Candidate selection is not promoted as a
quality win yet: it still needs the 1,000-row reviewed benchmark and real
latency/meaning measurements on both engines.
