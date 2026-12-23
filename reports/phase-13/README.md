# Paired development study · 2026-12-23 UTC

Run from the repository with the existing environment and previously approved assets. No install or acquisition on launch.

```sh
.venv/bin/python -m v2v.upgrade check
.venv/bin/python -m v2v.quality
.venv/bin/python -m v2v.probes
.venv/bin/python -m v2v.quality_report
.venv/bin/python -m v2v.studies 13
.venv/bin/python -m v2v.model_demo --profile small
```

Use one writer. The report combines the newest quality and probes files. Later scorecards stay private. The verifier checks the original digest and recomputes scores. The silent demo also accepts retry or tiny (default and rollback). See [model review](MODELS.md).

The frozen development manifest identifies exact clips. Whole utterance and 4 s stride use the same 30 inputs, selected language and one zero warm-up per engine. Elapsed processing milliseconds include redecoding, exclude source pacing and load. Stable includes finals. WER uses whitespace words and CER uses code points after NFC, case folding and whitespace collapse. Raw edit counts use original case and punctuation. See summary.json for each language, conflict and timing statistics. Corpus chrF2 uses case-sensitive character orders 1–6 without whitespace, effective order. Each MT condition has 60 direct rows including failures. One MT warm-up. Greedy failures remain empty in the paired counterfactual. Timing includes retry. The model API strips EOS, so early termination cannot certify completeness.

Separate Tiny probes use shortest clips, 2 s stride unless fast (1 s), beam 3, automatic language, 3 s context with physical overlap, 1% amplitude with two onset settings, seeded noise, silence, gap/repetition, cross-language concatenation and interrupted input. Compare two vs three consecutive agreements offline. Peak process RSS is cumulative for these diagnostics. Four authored speech sets vary rate, pitch and batching independently. Callback and leading silence are distinct. No listening, acoustic or speaker judgments. Per-model peak RAM, semantic error labels, optimized MT segmentation and decoder state reuse remain open.

|30 dev clips|WER %|CER %|Processing RTF|
|---|---:|---:|---:|
|Tiny whole|58.12|27.75|0.031|
|Small whole|29.41|11.20|0.168|
|Tiny incremental|58.68|28.06|0.077|
|Small incremental|28.99|11.17|0.396|

Clean chrF 44.347, Tiny incremental 24.642 → 25.221 after retry (5/60 capped, 0/60 empty after retry), Small 36.267 (0/60 capped or empty). Recovered outputs need critical-meaning review. No promotion. All three silence controls stayed empty, quiet English and Vietnamese failed both onset settings and auto Urdu was blank. Whole-process RSS after unload 886865920 bytes. Wall clock jumped during offline work. These RTFs are processing proxies only. Separate Small stride-2 paced en → ur smoke produced a private playable buffer at 5020 ms after source start, withheld.
