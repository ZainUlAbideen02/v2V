# Frozen paced loop · 2026-12-23 UTC

Run from the project with no other model workers. Each command creates new timestamped evidence. A stopped process leaves a journal under private/phase-13-17. Restart the affected command from zero. Do not concatenate runs.

```sh
.venv/bin/python -m v2v.matched serial
.venv/bin/python -m v2v.matched deadline
.venv/bin/python -m v2v.matched candidate
.venv/bin/python -m v2v.matched candidate --minutes 30
.venv/bin/python -m v2v.matched report
.venv/bin/python -m v2v.studies 16
.venv/bin/python -m v2v.check_matched
```

Independent fresh process per configuration. One Stack warm-up for each component, then persistent Tiny FP32 and M2M100 int8, CPU four threads each, exact 61,440-sample shortest dev clip, en → ur, 2 s stride, real 20 ms pacing. No cached outputs. Serial waits for each final, deadline admits up to two jobs, candidate changes only 175 → 185 words/min. A busy rejection counts as deferred. Every deadline is 3840 ms from the last. Wall minus monotonic discrepancy over 2 s invalidates affected windows. A window includes every source starting before its cutoff, including the last tail. Nested windows are correlated.

summary.json contains accessible numerical series by zero-based index with start slip, first private playable time relative to the immutable deadline, virtual debt on arrival and admission. Stages are relative to scheduled source start except queue high-water delay, MT job age, debt, RSS bytes and ASR processing ratio. Stable can be final. MT here means tentative. Drain event is completion of generation. Virtual drain assumes uninterrupted consumption of accepted frames with no hardware output. Admission rejects debt above 1500 ms and keeps captions. No actual consumption or eligible commitments. Slope is end-to-end change in slip per minute. CPU seconds and RSS sampled per job privately. No human usefulness, listening or fault-free continuous conversation claim.

Historical mixed windows, overlap and slow consumers are separate workloads. This comparison isolates scheduling on one clip. It does not test broader quality, accelerator performance, incremental decoder caching or production capacity. Keep baseline defaults. Under three seconds is impossible here with a 3840 ms input and final-only synthesis.

|Trial|n|Playable p50 / p95 ms|Debt p50 / p95 ms|Deferred|Start slip p95 ms|
|---|---:|---:|---:|---:|---:|
|Serial|16|16170 / 25187|403 / 1000|0|19955|
|Deadline|16|5154 / 5230|1390 / 2848|5|5.3|
|Candidate|16|5330 / 5656|800 / 2344|5|5.4|
|Candidate nested 5 min|79|5243 / 5688|1093 / 2329|26|5.5|

Each standalone comparison saw 0/16 below three seconds. Exactly one distinct final hypothesis across trials. Deadline scheduling resolves admission drift while shifting pressure to the virtual audio queue. Faster voice does not fix deferrals. Both 30-minute attempts were interrupted, first after 197 clock-consistent jobs with a 593.6 s discrepancy on job 198, then a 24.9 s gap on retry. The longest complete planned window is five minutes. Neither 15 nor 30 minutes passed. Do not count historical runs as this configuration. Restart with the candidate command above when the host is active.
