# Scheduling · 2026-12-22 UTC

Run `.venv/bin/python -m v2v.stress` for a new one-minute report. Use --minutes 30 --stride 4 for a longer journal. `.venv/bin/python -m v2v.audit_runs 8` and `.venv/bin/python -m v2v.comparison` verify the recorded minute and paired study. Reproduce using `.venv/bin/python -m v2v.cascade --mode batch --save` and `.venv/bin/python -m v2v.cascade --source vi --target en --save`, then pass both private filenames to v2v.comparison. Each generator updates its local report.

| Offline paired configuration | WER | chrF2 | Nonempty PCM /60 | First playable p50 / p95 ms |
|---|---:|---:|---:|---:|
| Whole | 58.12% | 24.71 | 55 | 884 / 3907 |
| Incremental, stride 4 | 58.68% | 24.64 | 55 | 1776 / 8007 |

All 30 dev clips processed once per configuration, two target jobs per clip, six directions. References joined after predictions by source and alignment. Latencies include serial target contention. These are offline compute times. Five capped finals each. Incremental had 11 capped calls including tentative work, 21 coalesced updates and three ASR conflicts. Simulating a fully closed gate on these finals withholds 60/60. On the separate paced Vietnamese to English trial, first caption at 2135 ms, tentative MT at 2209 ms and playable buffer at 7825 ms after the 7324 ms input endpoint. No early speech.

The sustained test repeats the shortest dev clip without cached answers. Each source replay is paced. Report delay from the ideal concatenated schedule, including all inter-trial setup and processing. The next trial starts after the previous finishes. Virtual listener debt is estimated from buffer availability and full generated duration. Above 1500 ms prior debt, withhold the next simulated submission. Generation still runs. No actual device or independent continuous capture. CPU reference retained. No verified accelerator comparison, language-quality gain, bounded upstream drift or long-form reliability claim. RSS is sampled. Two deterministic queue tests cover idle and overload.

The initial 62.64 s run repeated 12 clips at 2 s stride. First playable p50/p95 5205/5313 ms, 0/12 early, peak capture backlog 154 ms, no dropped frames, maximum virtual debt 5710 ms and upstream slip 15199 ms. See summary.json. This fails a sustained low-delay objective.
