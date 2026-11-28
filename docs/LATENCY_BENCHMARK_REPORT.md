# Latency benchmark

The numbers in this file are the earlier run (about 15:24 Asia/Dhaka, n=25 HTTP and n=5 for the database path). The later audit, with n=200 and the batch insert change, is in `docs/FINAL_ENGINEERING_AUDIT.md`. Do not average the two runs.

Measured 28 November 2026, about 15:24 Asia/Dhaka, on the same 4-CPU Linux host as training. The API and Postgres were local. The target in the proposal is p95 end-to-end scoring under 50 ms for batches of 1, 10, 50, and 100.

Two different clocks are reported. They are not averaged.

## Model and decision stages

`POST /api/v1/benchmarks/latency` as the ML user. Inference, preprocess, decision, and serialization used 30 repeats. The full service path, which includes the database commit, used 5 repeats. Samples start at simulation-pool index 80 so they skip the leading fraud block, and they are stored as `source=benchmark`, which does not enter the investigation queue.

| Stage | Batch | n | Median ms | p95 ms | Against 50 ms |
| --- | --- | --- | --- | --- | --- |
| Preprocess | 1 | 30 | 0.005 | 0.008 | inside |
| Preprocess | 10 | 30 | 0.005 | 0.007 | inside |
| Preprocess | 50 | 30 | 0.006 | 0.009 | inside |
| Preprocess | 100 | 30 | 0.007 | 0.010 | inside |
| Inference | 1 | 30 | 0.227 | 0.520 | inside |
| Inference | 10 | 30 | 0.239 | 0.354 | inside |
| Inference | 50 | 30 | 0.269 | 0.389 | inside |
| Inference | 100 | 30 | 0.292 | 0.348 | inside |
| Decision | 1 | 30 | 0.002 | 0.004 | inside |
| Decision | 10 | 30 | 0.007 | 0.007 | inside |
| Decision | 50 | 30 | 0.023 | 0.024 | inside |
| Decision | 100 | 30 | 0.043 | 0.050 | inside |
| Serialization | 1 | 30 | 0.004 | 0.009 | inside |
| Serialization | 100 | 30 | 0.005 | 0.008 | inside |
| Full service, including commit | 1 | 5 | 3.052 | 5.716 | inside |
| Full service, including commit | 10 | 5 | 9.554 | 10.748 | inside |
| Full service, including commit | 50 | 5 | 37.245 | 58.205 | outside |
| Full service, including commit | 100 | 5 | 65.409 | 68.015 | outside |

A p95 of five samples is almost the maximum. The batch-50 and batch-100 misses are real, and the sample is thin.

Inference wall time for a batch of 50, 10 repeats: p95 0.950 ms at concurrency 1, and 1.508 ms at concurrency 4. That is model time only.

One `load_model` call took 0.855 ms and the following single inference took 0.644 ms. The file was already in the page cache because the API process had loaded the same booster. This is not a cold boot.

## Full HTTP

`scripts/benchmark_http.py` against the running API, 25 sequential `score-batch` calls per batch size, after one warmup call. These rows use `source=api` because the public schema cannot set `source`. They were deleted from the transactions table after the latency rows were stored, so the demo queue is not those 4,000-plus rows. The latency table still holds the measurements. Failure rate was 0.

| Batch | n | Mean ms | Median ms | p95 ms | p99 ms | Max ms | Against 50 ms |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 25 | 6.31 | 6.30 | 6.92 | 7.56 | 7.76 | inside |
| 10 | 25 | 12.80 | 12.46 | 14.08 | 14.62 | 14.79 | inside |
| 50 | 25 | 39.51 | 39.24 | 42.52 | 42.88 | 42.94 | inside |
| 100 | 25 | 73.50 | 72.28 | 82.23 | 87.58 | 88.86 | outside |

Four concurrent HTTP batch-10 requests, 15 waves, wall-clock p95 148.1 ms (median 127.2 ms). That number is the time until all four return, not a per-request percentile.

The in-process service path missed 50 ms at batch 50 (p95 58.2 ms) while the later HTTP run at batch 50 was inside (p95 42.5 ms). Both stand. The service sample is n=5 and ran first. The HTTP sample is n=25 and ran against a warmer database. Batch 100 misses on both clocks.

## What the overview shows

After the demo simulation, the overview's stored-latency p95 was 2.22 ms across the 241 non-benchmark scores. That figure is the service timer written on each row. It is not the HTTP benchmark, and the page says so.

One additional HTTP score of a single fraud vector, measured from the client with a fresh connection, took 27.6 ms. One sample is not a percentile.
