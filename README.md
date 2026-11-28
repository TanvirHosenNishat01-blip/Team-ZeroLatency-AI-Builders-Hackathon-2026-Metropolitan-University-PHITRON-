The original hackathon proposal README is kept at `docs/hackathon-proposal-readme.md`.

# FraudPulse AI

Team LatencyZero. Cost-sensitive fraud scoring for the public ULB credit-card file. The score returns before TreeSHAP runs. Dashboards read the API. They do not paste metrics into the page.

Champion: `xgboost_standard-v1` (XGBoost 2.1.3). The decision threshold was chosen on validation only, at cost 10 for a missed fraud and 1 for an extra review. The stored threshold is `0.09999999999999999` (shown as 0.1000). No SMOTE. A score is a review signal, not a payment authorization and not a calibrated fraud probability.

Checked again on this machine on 28 November 2026, evening Asia/Dhaka. The API, Postgres, Redis, and the dashboard were already up. The checks below were executed, not copied from an older note.

## What is running

| Piece | Where |
| --- | --- |
| API | `http://127.0.0.1:8000` |
| Dashboards | `http://127.0.0.1:5173` (proxies `/api`, `/health`, and `/ready` to the API) |
| Postgres 16 | `127.0.0.1:5432`, database `fraudpulse`, user `fraudpulse` |
| Redis 7 | `127.0.0.1:6379` |
| Champion file | `artifacts/model.ubj` is enough to score. The CSV is not in git. |

`GET /ready` on both ports returned `ready`, model `xgboost_standard-v1`, Redis `ok`.

Demo accounts, all local and obvious:

| Role | Email | Password | What the screen shows |
| --- | --- | --- | --- |
| Payment operations | `ops@fraudpulse.local` | `demo-ops-pass` | Overview, live transactions, investigations, latency, simulation, research |
| Fraud analyst | `analyst@fraudpulse.local` | `demo-analyst-pass` | Those, plus explanations. No simulation, drift, performance, or governance in the menu |
| ML engineer | `ml@fraudpulse.local` | `demo-ml-pass` | Every page |

The menu is filtered in the browser. On the API, every signed-in role can read transactions, drift, and model metrics. An analyst or an ML engineer can update a case. Payment operations cannot. Retrain, promote, rollback, settings, the user list, and the audit log are ML-only.

The header control **Simple view** / **Advanced view** is remembered in this browser (`sessionStorage` key `fp_view`). Simple is the default. Advanced adds the drift statistics, the performance curves and comparison table, and the training-sample explanation list. It does not unlock a page the role cannot open.

Times in the UI are Asia/Dhaka (UTC+6), labeled `Dhaka`. Stored timestamps are UTC.

## Native start

From `/agent`, with the virtualenv at `/agent/.venv`. Docker Compose is in the repo and was not executed here, because `docker` is not installed on this machine.

```bash
sudo pg_ctlcluster 16 main start
redis-server --daemonize yes --bind 127.0.0.1 --port 6379
cd /agent/backend && PYTHONPATH=/agent/backend:/agent/ml /agent/.venv/bin/alembic upgrade head
cd /agent/backend && PYTHONPATH=/agent/backend:/agent/ml /agent/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
cd /agent/frontend && npm run dev -- --host 127.0.0.1 --port 5173
```

`AUTO_SEED=true` creates the three demo users and the champion row on an empty database. Download the CSV with `scripts/download_dataset.sh` before retraining.

## Logic that was checked

Backend pytest, 17 passed:

```bash
cd /agent && PYTHONPATH=/agent/backend:/agent/ml /agent/.venv/bin/python -m pytest backend/tests -q
```

Those tests cover cost math, the validation-only threshold, no SMOTE and no label in the features, TreeSHAP reconstruction, PSI with pending labels excluded, auth, the daily cap of 100 under 8 threads, a batch that persists every row, duplicate transactions, a rejected card field, delayed labels, investigation notes that do not write a verified label, retrain refusal without mature labels, and promote then rollback to `xgboost_standard-v1`.

Frontend, typecheck clean and vitest 6 passed:

```bash
cd /agent/frontend && npx tsc -b --pretty false --noEmit && npx vitest run
```

Live API, same process that is serving the demo:

- All three demo logins returned 200. No token on overview returned 401.
- Payment operations and the analyst received 403 on retrain. Payment operations received 403 on a settings write. The analyst received 403 on the user list. The ML engineer received 200.
- One score of a zero component vector (`readme-smoke-115013`, amount 1) returned `APPROVE`, low risk, score about 0.0005, model `xgboost_standard-v1`, and it was not admitted to the queue. The same id again returned 409. A body with `pan` returned 422.
- Loaded test result for the champion: PR-AUC 0.760, ROC-AUC 0.980, precision 0.696, recall 0.750, cost 147. Validation PR-AUC 0.870. These are the chronological test figures.
- Drift on the current window: tier 1 significant, recommendation watch, concept drift confirmed false, auto-replace false. Tier 2 on the simulation cohort: 240 mature labels, 0 pending, degradation false, PR-AUC 0.964, cost 30. That 0.964 is not the test PR-AUC of 0.760.
- Overview at the start of this check: 242 processed, 17 of 100 investigation slots, 0 overflow, model loaded. The smoke score added one approved row and did not take a slot.

## Measured latency

Use `docs/FINAL_ENGINEERING_AUDIT.md` for the later run. `docs/LATENCY_BENCHMARK_REPORT.md` is the earlier run and is not an average with this one.

Full HTTP p95, n=200, stored 28 November 2026 at 16:43 Asia/Dhaka. Failure rate 0. The p95 target is 50 ms.

| Batch | p95 | p99 | Against 50 ms at p95 |
| --- | --- | --- | --- |
| 1 | 7.18 ms | 7.81 ms | inside |
| 10 | 9.43 ms | 10.33 ms | inside |
| 50 | 17.52 ms | 32.77 ms | inside |
| 100 | 27.96 ms | 83.79 ms | inside |

Batch 100 p99 is 83.79 ms and the max is 90.60 ms. A p95 inside 50 ms does not mean every request finishes within 50 ms. Four overlapping HTTP batch-10 calls had a group wall p95 of 104.56 ms.

## Documents

Start with `docs/README.md`. The later write-ups are `docs/FINAL_ENGINEERING_AUDIT.md`, `docs/FINAL_UI_UX_REFINEMENT_REPORT.md`, `docs/FINAL_PREMIUM_UI_UX_REPORT.md`, and `docs/REQUIREMENT_TRACEABILITY.md`.

## Limits

The demo JWT secret and the three passwords are obvious. This is not a PCI-DSS control set. The rate limit is 300 requests per minute in one process. LightGBM was not trained. MLflow is not wired. Docker was not run.
