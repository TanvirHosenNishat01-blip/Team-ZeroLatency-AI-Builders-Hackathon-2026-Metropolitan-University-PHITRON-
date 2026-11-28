# Test report

Run on 28 November 2026, after the dashboard fixes, on the same machine as training.

## Backend

```bash
cd /agent && PYTHONPATH=/agent/backend:/agent/ml /agent/.venv/bin/python -m pytest backend/tests -q
```

Result: 14 passed, exit code 0, about 15 seconds. Pytest printed `.............. [100%]`. Warnings, not failures: pytest-asyncio fixture-loop scope unset, matplotlib pyparsing deprecations, and a SHAP/numpy dtype deprecation (909 of those from `test_api.py` importing the explainer).

| Test | What it checks |
| --- | --- |
| `test_cost_math` | `10*FN + FP` arithmetic |
| `test_threshold_comes_from_validation_scores_only` | The saved threshold matches a fresh search on `validation_scores.npz` and beats 0.5 on validation cost |
| `test_no_smote_and_no_label_in_features` | No SMOTE, no `Class` in the feature list, scoring module does not import SHAP |
| `test_scaler_and_reproducible_fixture` | Training-mean amount scales to 0, and raw test rows rescore to the stored fixtures |
| `test_tree_shap_reconstruction_and_labels` | Both methods reconstruct the margin, and labels stay PCA wording |
| `test_psi_shift_and_pending_labels_are_not_legitimate` | Stable noise stays under PSI 0.10, a +2 shift exceeds 0.25, and 12 pending labels are not a degradation |
| `test_auth_and_rbac` | Login and a payment-ops denial on a protected read |
| `test_score_batch_duplicate_and_no_shap_on_path` | Batch scoring, duplicate external id, and a raising `explain_row` that does not fail the score |
| `test_worker_failure_keeps_the_event` | A crashing worker leaves the explanation queued and the alert in place |
| `test_daily_cap_and_concurrent_admission` | 8 threads, 160 high-risk rows, exactly 100 alerts and 60 overflow |
| `test_delayed_labels_and_drift_language` | A future `mature_at` stays out of tier 2, and `concept_drift_confirmed` is false |
| `test_investigation_note_does_not_write_a_label` | Analyst status is not a chargeback label |
| `test_retrain_promote_and_rollback` | Benchmark retrain with 30 rounds, promote with the weaker-candidate acknowledgement, rollback restores `current.json` |
| `test_simulation_is_labeled` | Offline volume 6, seed 42, rows marked simulation |

The retrain test writes candidate files under `artifacts/models/`. Those files are not the champion. `artifacts/current.json` points at `xgboost_standard-v1`.

## Frontend

```bash
cd /agent/frontend && npx tsc -b --pretty false --noEmit && npx vitest run
```

Typecheck exit 0. Vitest 2.1.9: 1 file, 3 tests passed, about 0.9 seconds. The tests render login, an overview fixture, and an error state with mocked `fetch`. They do not hit the API.

React Router printed two v7 future-flag warnings during the tests.

## Browser

A walkthrough signed in as `ml@fraudpulse.local` and opened all ten pages against the live API. Overview showed 241 processed, model `xgboost_standard-v1`, queue 16/100, drift significant. Saving an investigation note returned 200. Explanations showed PCA labels and the non-causal disclaimer. Drift showed concept drift confirmed false and auto-replace false. Performance showed test PR-AUC 0.760 and cost 147. Latency showed full HTTP batch-100 p95 82.23, marked outside the 50 ms target. Simulation showed the completed covariate-shift run. Governance showed the champion and cap 100. Research showed the limitation about 52 test frauds. A 390 px viewport kept Overview readable behind a Menu button.

A second browser pass, after those fixes, confirmed three things. The status control on `demo-fraud-1` opened on New, and the note still read "browser check — 28 Nov, 15:28:37 Dhaka". The four performance charts were drawn immediately, and the precision-recall axis read 0.00, 0.25, 0.50, 0.75, 1.00. Drift history lines end with Dhaka. The 15-digit calibration value was not visible. Small calibration ticks use scientific notation such as `3.0e-3`. The production bundle was built with `npm run build` (Vite 6.4.6, exit 0). The JavaScript chunk is 693 kB before gzip (201 kB gzip), which Vite warns about. It was not code-split.

## Not run

`docker compose up` was not run. `npm run build` is recorded in the engineering report only if the command had finished when that report was written. No test was marked passed without a run.
