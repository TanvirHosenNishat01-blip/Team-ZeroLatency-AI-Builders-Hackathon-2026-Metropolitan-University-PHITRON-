# Final engineering audit

Measured 28 November 2026, 16:42–16:46 Asia/Dhaka, on the same 4-CPU host as the earlier run. Champion remains `xgboost_standard-v1`. Nothing in this pass refit the booster or moved the validation threshold.

The earlier numbers (about 15:24 Asia/Dhaka) stay in `docs/LATENCY_BENCHMARK_REPORT.md`. This file is the later measurement only.

## What changed

Batch scoring assigned ids in Python, inserted every parent transaction in one statement, then inserted predictions, alerts, and queued explanations, then committed once. A failed insert still rolls the batch back. `synchronous_commit` was not turned off. TreeSHAP is still enqueued after the commit, and a Redis failure still leaves the row queued.

The first version of that change inserted explanations before the parent row and failed the foreign key. Tests caught it. Parents are flushed before children.

The latency table now shows when a row was measured, the sample count, and a short `vs 50` verdict, so the 15:24 run and the 16:43 run are not the same unlabeled block.

## Latency, before and after

Target: p95 of a full HTTP score under 50 ms for batches 1, 10, 50, and 100. Failure rate was 0 in every row below.

HTTP before, n=25, about 15:24 Asia/Dhaka. HTTP after, n=200, stored at 16:43 Asia/Dhaka. The after run used a temporary process limit of 100,000 requests per minute because 800 calls exceed the demo limit of 300 per minute. That limit is an environment override for the measurement process. The code default is still 300, and the API was restarted on the default before the UI check.

| Batch | Before p50 / p95 | After p50 / p95 / p99 / max | p95 vs 50 ms |
| --- | --- | --- | --- |
| 1 | 6.30 / 6.92 | 6.05 / 7.18 / 7.81 / 12.60 | inside |
| 10 | 12.46 / 14.08 | 8.31 / 9.43 / 10.33 / 12.42 | inside |
| 50 | 39.24 / 42.52 | 15.91 / 17.52 / 32.77 / 77.46 | inside |
| 100 | 72.28 / 82.23 | 24.72 / 27.96 / 83.79 / 90.60 | inside |

Batch 1 p95 moved from 6.92 ms (n=25) to 7.18 ms (n=200). Both are inside the target. The gain is on the larger batches.

In-process `full_service_db` includes the synchronous commit and excludes HTTP. Before used n=5. After used n=200, stored at 16:42 Asia/Dhaka. Source was `benchmark`, so these rows did not enter the investigation cap. They were deleted from `transactions` after the latency rows were stored.

| Batch | Before p50 / p95 | After p50 / p95 / p99 / max | p95 vs 50 ms |
| --- | --- | --- | --- |
| 1 | 3.05 / 5.72 | 2.47 / 3.10 / 3.47 / 7.08 | inside |
| 10 | 9.55 / 10.75 | 4.80 / 6.02 / 14.70 / 32.60 | inside |
| 50 | 37.25 / 58.21 | 11.08 / 12.11 / 17.66 / 50.29 | inside |
| 100 | 65.41 / 68.02 | 16.81 / 22.03 / 56.06 / 56.71 | inside |

One profiled batch of 100, after the change, took 15.82 ms of wall time and issued 3 statements. Cursor time summed to 5.93 ms: predictions insert 2.84 ms, transactions insert 2.46 ms, the duplicate-id select 0.62 ms. The rest is Python plus the synchronous commit. Inference on this host is still about 0.3 ms p95 (n=30).

Four concurrent HTTP batch-10 calls, wall time until all four return, n=15: p95 104.56 ms (before 148.14 ms). That figure is not a single-request percentile.

## Other checks run in this pass

- Backend pytest: 17 passed, including the new batch-persist test, the users payload test, and the refusal to retrain with no mature labels. The daily-cap test still admits exactly 100 and overflows 60 under 8 threads of 20.
- Frontend vitest: 4 passed. The new case renders one latency row inside the target and one outside, with the sample count and a Dhaka timestamp.
- Async TreeSHAP: one live score of the first simulation-pool fraud returned 0.9665, critical, DECLINE, admitted. The worker then marked the explanation ready on the margin log-odds space, cosine 0.972, Pearson 0.969. A separate one-row comparison of path-dependent and interventional TreeSHAP on the training background gave cosine 0.935, Pearson 0.933, reconstruction errors 1.4e-7 and 2.3e-7.
- Drift, read from the API with recording off, then confirmed in the browser: tier 1 significant, recommendation watch, score PSI 3.750, score KS 0.335. Concept drift confirmed false. Auto-replace false. Unlabeled shift suspected true. Tier 2: 240 mature, 0 pending, pending labels excluded, degradation false, PR-AUC 0.964, cost 30. That cohort is the elevated simulation mix, not a replacement for the champion test PR-AUC.
- Retrain, promote, and rollback: the existing API test promoted a candidate and rolled back to `xgboost_standard-v1`. A retrain with no mature labels returned 409. An operations user and an analyst received 403 on governance writes. `artifacts/current.json` and `/ready` still name `xgboost_standard-v1`.
- Security spot check: a body with `pan` returned 422 extra_forbidden. `GET /users` does not contain a password or hash field.
- Browser: Latency, Drift, and Investigations loaded with no console errors. The latency header `vs 50` is fully visible at 1280 px. Investigations showed 17/100 admitted. The extra case is the live TreeSHAP score above. Times that are shown end with Dhaka.

## Remaining limitations

- HTTP batch 100 p99 is 83.79 ms and the max is 90.60 ms. In-process batch 100 p99 is 56.06 ms. The p95 target is met. The tail is not under 50 ms.
- The four-wide concurrent wall p95 is 104.56 ms. It measures four overlapping requests.
- The demo rate limit is still 300 requests per minute per process. It is not shared across processes.
- The demo JWT secret and the three demo passwords are unchanged. This is not a PCI-DSS control set.
- Docker Compose was not executed in this pass.
- LightGBM was not trained. MLflow is not wired.
- The champion was not replaced. No new validation run justified a change.
