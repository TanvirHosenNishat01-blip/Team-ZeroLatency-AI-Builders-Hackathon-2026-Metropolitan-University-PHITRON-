# Requirement traceability

This matrix covers the final audit pass on 28 November 2026. Evidence is a test, a stored measurement, or a page that was opened. Items that remain open are marked that way.

| Requirement | Result | Evidence |
| --- | --- | --- |
| Full HTTP p95 under 50 ms for batches 1, 10, 50, 100 | Met on p95 | `latency_benchmarks` stage `full_http`, n=200, 16:43 Asia/Dhaka. p95: 7.18, 9.43, 17.52, 27.96 ms. See `docs/FINAL_ENGINEERING_AUDIT.md`. |
| p99 also under 50 ms | Not claimed | Batch 100 HTTP p99 is 83.79 ms. Batch 100 in-process p99 is 56.06 ms. |
| Database commit kept, and profiled | Met | One parent insert, then children, then one synchronous commit. Profiled batch 100: 3 statements, 15.82 ms wall. `synchronous_commit` was not disabled. |
| At least 200 measured requests per batch where feasible | Met for the four HTTP sizes and the four in-process sizes | n=200, failure rate 0. Concurrent wall remains n=15 because it is a different metric. |
| Asynchronous TreeSHAP, both methods compared | Met | Live explanation reached `ready` after the score returned. Path-dependent vs interventional cosine 0.935, reconstruction under 1e-6. Pytest `test_tree_shap_reconstruction_and_labels`. |
| Daily cap of 100 under concurrency | Met | Pytest: 8 threads × 20 high-risk scores → 100 alerts and 60 overflow. |
| Both drift tiers and delayed labels | Met | API and browser: tier 1 significant / watch, concept drift false, auto-replace false. Tier 2 degradation false, pending excluded. Pytest covers pending labels and delayed maturity. |
| Retrain, promote, rollback | Met | Pytest promotes a candidate and restores `xgboost_standard-v1`. Retrain with no mature labels returns 409. Analyst and operations governance writes return 403. |
| Champion preserved | Met | `/ready` and `artifacts/current.json` are `xgboost_standard-v1`. No new fit was promoted. |
| Backend and frontend tests expanded | Met | Pytest 17 passed (was 14). Vitest 4 passed (was 3). New cases: batch persistence, password field absent, retrain refusal, latency inside/outside. |
| Security and leakage | Met for this pass, with known demo limits | Extra `pan` is 422. Users payload has no password. Class is not a feature (existing test). Demo secret and per-process rate limit remain. |
| UI | Met after one fix | Latency rows were indistinguishable. The table now shows measured time (Dhaka), n, and `vs 50`. Checked at 1280 px: the last header is fully visible. Drift and Investigations loaded. |
| No fabricated latency, no dropped persistence | Met | Figures above are the stored rows. Benchmark transactions were deleted after the latency rows were kept. |
