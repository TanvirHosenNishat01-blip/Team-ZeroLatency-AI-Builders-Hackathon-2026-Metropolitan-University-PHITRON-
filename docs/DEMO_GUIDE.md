# Demo guide

Open `http://127.0.0.1:5173` and sign in as `ml@fraudpulse.local` / `demo-ml-pass`. That role can see every page. Payment operations cannot open explanations, drift, performance, or governance. Analysts can investigate and cannot retrain.

Times on screen are Asia/Dhaka, with the word `Dhaka` after the clock time. The database stores UTC.

## What is already in the database

Loaded by the API on this machine, not by a fixture baked into the React bundle.

| Item | Value |
| --- | --- |
| Transactions | 241 (240 simulation, 1 API score `demo-fraud-1`) |
| Alerts | 16, all explanations `ready`, 0 overflow, cap 100 |
| One note | "browser check" on `demo-fraud-1`, saved during the UI walkthrough |
| Mature fraud labels | 18, all `is_simulation` |
| Observed missed fraud amount | 20.90 (mature frauds scored under the threshold) |
| Estimated avoided loss | 1,178.88 (mature frauds scored at or above it; not recovered cash) |
| Drift | significant, recommendation watch, concept drift confirmed false |
| Champion | `xgboost_standard-v1` |

Two offline simulations produced that window:

1. Baseline, seed 7, volume 80, prevalence 0.12, label delay 0. Completed in under a second.
2. Covariate shift (V1–V4 += 2), seed 11, volume 160, prevalence 0.05, label delay 0.

Prevalence 0.12 and 0.05 are controls. The chronological test rate is about 0.122 percent. The drift page is supposed to look alarmed on tier 1. That alarm is the shift plus the later timestamps, not a confirmed change in P(Y|X). Tier 2 on this elevated mix reported PR-AUC 0.964 and cost 30, and the degradation flag stayed false. Do not read 0.964 as a better test result than 0.760.

`demo-fraud-1` is the first row of the simulation pool, scored through the public API. Score 0.9665, critical, DECLINE, admitted. Its explanation is the one to open on the explanations page.

## Pages

1. Overview. Processed, queue, drift, and the two loss figures. The p95 on this page is the stored service timer (2.2 ms on this window), not the HTTP benchmark.
2. Live monitor. Scores, decisions, and the Dhaka timestamp.
3. Investigations. Ranked by score. The status control opens on the case's current status. Saving a note does not write a verified label.
4. Explanations. Reason codes and the non-causal disclaimer. V14 leads the demo fraud.
5. Drift sentinel. Score PSI 3.747, recommendation watch, concept drift confirmed false.
6. Performance. The comparison table, test PR-AUC 0.760, cost 147. Test curves are labeled as not used for selection.
7. Latency. The stored benchmark, including full HTTP batch 100 p95 82.2 ms, outside the 50 ms line.
8. Simulation lab. The last run is the covariate shift, 160/160, completed. Starting another run adds rows and can move the drift window. The form says the rows are a simulation.
9. Governance. Threshold near 0.10, cap 100, champion row. Retrain and promote stay manual. Rollback only restores an archived champion.
10. Research. The same measured numbers, the B2B paragraph as narrative with no billing, and the references.

## Resetting the demo window

The benchmark HTTP rows were removed after measurement so they would not fill the monitor. Latency rows were kept. To rebuild a similar window, sign in as the ML user and start an offline simulation. Leave the prevalence label visible. A delay of 0 makes labels mature immediately, which is a demo convenience and not a claim that chargebacks arrive instantly.
