# Phase 2 · Multilingual evaluation pilot

**Pipeline tested. Pilot ready for independent review. Speaker certification blocked.** On 2026-12-22 UTC the local build produced 300 task records from 60 real recordings and their human-authored multilingual reference material. No training rows, generated examples, models or inference contributed to the pilot.

[Aggregate JSON](summary.json) · [Source audit and attribution](SOURCES.md) · [Schema and thresholds](SCHEMA.md) · [Asset hashes](../../v2v/fleurs-sha256.json)

## Coverage

| Language | Dev clips | Dev seconds | Test clips | Test seconds | Total seconds |
|---|---:|---:|---:|---:|---:|
| Urdu | 10 | 99.42 | 10 | 95.04 | 194.46 |
| Vietnamese | 10 | 98.58 | 10 | 138.24 | 236.82 |
| English control | 10 | 82.12 | 10 | 97.74 | 179.86 |
| Total | 30 | 280.12 | 30 | 331.02 | 611.14 |

| Ordered direction | Text dev / test | Speech to target text dev / test |
|---|---:|---:|
| Urdu → Vietnamese | 10 / 10 | 10 / 10 |
| Vietnamese → Urdu | 10 / 10 | 10 / 10 |
| Urdu → English | 10 / 10 | 10 / 10 |
| English → Urdu | 10 / 10 | 10 / 10 |
| Vietnamese → English | 10 / 10 | 10 / 10 |
| English → Vietnamese | 10 / 10 | 10 / 10 |

- **ASR.** 60 recordings with same-language source prompts. Every WAV decoded successfully. Unique speech totals 10 min 11.14 s.
- **Text translation.** 20 shared prompts in six directions yield 120 records. The FLEURS source text IDs document human multiway alignment. Direct translations commissioned between the priority languages number zero.
- **Speech translation.** 120 linked target references, two per ASR clip. These reuse the 60 recordings. The source speech need not be present in the separately sampled text-only subset.
- **Fixtures.** Zero in all counts. Generated clips and artificial text exist only in isolated tests.

## Checks and limitations

Each of 248 complete WAV members was checked against its index and technical thresholds. Of 188 excluded members, 41 lacked a three-way reference, 7 repeated an already chosen prompt and 140 exceeded the quota. There were no technical audio rejections. A private quarantine ledger records one primary reason per excluded member.

Zero duplicate selected clips by file or decoded samples. Zero detected cross-split prompt or alignment overlap across 74 connected components. All 60 speaker identities are unknown. Speaker count and overlap are unavailable. No audio record is certified speaker-disjoint. No cross-source identity check was possible. Keep the official test partition held out from rule design, tuning and training.

Provisional source cues flagged 13 of 60 ASR prompts for negation and 13 for digits. No question mark was detected. The remaining semantic and acoustic categories are unknown. The [aggregate output](summary.json) breaks down provisional and unknown counts by task. Source associations and structural integrity were checked programmatically. A qualified human has not independently listened to these clips or assessed the translations for this project. Read encyclopedia prompts and archive prefixes limit generalization to live conversations.

**Freeze decision.** Propose only the content-disjoint multiway text pilot for reviewer consideration. Keep the speech subsets provisional. To certify them, obtain reliable speaker groups or a documented development/test separation guarantee covering the selected recordings. Otherwise source a separate licensed speech pilot with that evidence. Do not infer speakers from voices or metadata proxies.

## Reproduction

Use the existing environment at the repository root. No extra packages are required. All commands except the explicit online acquisition are offline. On a fresh setup inspect the projected size first. Only run acquisition if authorized. This Mac already has the verified cache.

```zsh
.venv/bin/python -m pip check
.venv/bin/python -m pytest -q
.venv/bin/python -m v2v.evaluation inspect
.venv/bin/python -m v2v.evaluation acquire --online
.venv/bin/python -m v2v.evaluation build
.venv/bin/python -m v2v.evaluation build
.venv/bin/python -m v2v.evaluation validate
.venv/bin/python -m v2v.evaluation audit
.venv/bin/python -m v2v.evaluation summary
.venv/bin/python -m v2v.evaluation verify
```

Run `.venv/bin/python -m v2v.evaluation audit --certify-speakers` separately. It returned **exit 1** as required. Ordinary audit reports unknown speaker coverage explicitly. Verification compares the reconstructed pilot against the published aggregate summary.

The 72 tests passed with zero skips or failures, including the 34 existing tests. Phase 2 tests use generated data and mocked network responses. The separate real-data runs used pinned Google FLEURS revision `70bb2e84b976b7e960aa89f1c648e09c59f894dd` and seed 1729. Both offline rebuilds matched all 406,951 manifest bytes. SHA-256 is `7627111f0c530a9588c530fa6c111264538a5efacfd47e2edc0ff2fe229cc276`.

## Storage and privacy

A fresh acquisition reserves at most 126 MiB of payload for six indexes and six ranges. Allow about 200 MiB for a single local build. The total payload cap is 250 MiB across runs, serialized through the local byte ledger. Downloads require bounded reads, identity encoding and exactly the requested partial response for audio. On interrupted reads the entire reservation counts. A damaged cache fails closed. Preserve it for inspection instead of resetting the ledger.

The measured payload was 128,327,175 bytes, including 577,317 bytes of source-audit metadata outside the standard reproduction path. This metric excludes protocol headers. Valid cached acquisition added zero bytes. Local logical size at review was 167,877,973 bytes including the 39,548,642-byte snapshot. Run records can increase that total.

Original compressed ranges and TSVs stay under ignored data/phase-2/ by revision. The private v1/&lt;manifest digest&gt;/ folder contains original WAVs, manifest.jsonl, quarantine.jsonl and sources.json. Reruns compare all bytes and leave earlier snapshots intact. Never publish those directories.
