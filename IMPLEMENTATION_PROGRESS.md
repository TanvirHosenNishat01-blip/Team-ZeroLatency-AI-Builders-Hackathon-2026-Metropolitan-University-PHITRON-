# Implementation progress

Updated 28 November 2026, 15:40 Asia/Dhaka. Local branch `cursor/fraudpulse-system-3a8c`. Nothing was pushed.

## Phase 1 — repository and data

Done. Monorepo initialized in `/agent`. CSV downloaded from the TensorFlow public mirror, SHA-256 `76274b691b16a6c49d3f159c883398e03ccd6d1ee12d9d8ee38f4b4b98551a89`. 284,807 raw rows, 1,081 exact duplicates dropped, 0 label conflicts, 283,726 rows kept. Chronological 70/15/15. Train 198,608 / 366 frauds, validation 42,559 / 55, test 42,559 / 52. Cross-split model-vector overlap is 0. No SMOTE. Report: `reports/data_quality.md`.

## Phase 2 — train and select

Done. Five fits on seed 42. Selected `xgboost_standard-v1` because validation PR-AUC 0.869925 beat the cost-sensitive variant's 0.846857. Threshold `0.09999999999999999` minimizes `10*FN+FP` on validation (cost 89 versus 140 at 0.5). Test, not used for selection: PR-AUC 0.759771, ROC-AUC 0.980382, precision 0.6964, recall 0.750, cost 147 (TN 42490, FP 17, FN 13, TP 39). Random forest's test cost was 138. It was not deployed. LightGBM was not trained. MLflow was not used. Booster saved sliced to 70 trees.

## Phase 3 — scoring API

Done. FastAPI, Postgres 16, Redis 7, JWT, bcrypt, RBAC. Score path does not call TreeSHAP. Daily cap of 100 is locked in the scoring transaction. Concurrent test: 160 submissions, exactly 100 alerts and 60 overflow. Duplicate external ids return 409. Extra fields such as PAN return 422.

## Phase 4 — explanations, drift, retrain

Done. Queue claim is a single UPDATE. Worker failure leaves the row queued and the alert in place. Both TreeSHAP methods reconstruct the margin within about 1e-6. Mean cosine on 40 rows is 0.957. Live drift after the shift simulation: status significant, score PSI 3.747, concept drift confirmed false, auto-replace false, tier-2 degradation false. Retrain, promote, and rollback were exercised in the test suite and the champion file was restored.

## Phase 5 — dashboards

Done. Ten pages on the live API. Typecheck clean, Vitest 3 passed, production build succeeded. Browser walkthrough as the ML user covered every page. A follow-up pass confirmed the investigation status defaults to the current case, chart axes use short ticks, and times are labeled Dhaka.

## Phase 6 — tests and latency

Done, with misses recorded. Backend pytest: 14 passed. HTTP p95, n=25: batch 1 is 6.92 ms, batch 10 is 14.08 ms, batch 50 is 42.52 ms, batch 100 is 82.23 ms. Batch 100 misses the 50 ms target. The in-process service-plus-commit path, n=5, misses at batch 50 (p95 58.2 ms) and batch 100 (p95 68.0 ms). Inference p95 is under 0.52 ms at every batch. Details: `docs/LATENCY_BENCHMARK_REPORT.md` and `docs/TEST_REPORT.md`.

## Phase 7 — demo, docs, compose

Done for the native path. Demo database holds the two simulations and `demo-fraud-1`. Documents under `docs/` are written from these measurements. `docker-compose.yml` and Dockerfiles are in the repo. Docker is not installed on this machine, so compose was not run.

## Deferred on purpose

LightGBM, MLflow, and a multi-process rate limit. The JWT secret and the three passwords are demo values.
