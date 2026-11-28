# FraudPulse AI

Cost-sensitive fraud scoring with the explanation path taken off the authorization request. The champion is a real XGBoost model trained on the public ULB credit-card file. Dashboards read the API. They do not contain pasted metrics.

This repository was built and measured on one Linux machine (4 CPUs, Python 3.12.3, XGBoost 2.1.3). Docker is described below and was not executed here, because `docker` is not installed on that machine.

## What is running

| Piece | Where |
| --- | --- |
| API | `http://127.0.0.1:8000` |
| Dashboards | `http://127.0.0.1:5173` |
| Postgres 16 | `127.0.0.1:5432`, database `fraudpulse`, user `fraudpulse` |
| Redis 7 | `127.0.0.1:6379` |
| Champion | `xgboost_standard-v1`, threshold `0.10` (stored `0.09999999999999999`) |

Demo accounts, all local and obvious:

| Role | Email | Password |
| --- | --- | --- |
| Payment operations | `ops@fraudpulse.local` | `demo-ops-pass` |
| Fraud analyst | `analyst@fraudpulse.local` | `demo-analyst-pass` |
| ML engineer | `ml@fraudpulse.local` | `demo-ml-pass` |

Times in the UI are Asia/Dhaka (UTC+6), labeled `Dhaka`. Stored timestamps are UTC.

## Native start

From `/agent`, with the virtualenv at `/agent/.venv`:

```bash
sudo pg_ctlcluster 16 main start
redis-server --daemonize yes --bind 127.0.0.1 --port 6379
cd /agent/backend && PYTHONPATH=/agent/backend:/agent/ml /agent/.venv/bin/alembic upgrade head
cd /agent/backend && PYTHONPATH=/agent/backend:/agent/ml /agent/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
cd /agent/frontend && npm run dev -- --host 127.0.0.1 --port 5173
```

`AUTO_SEED=true` creates the three demo users and the champion row on an empty database. The CSV is not in git. Download it with `scripts/download_dataset.sh` before retraining. The saved booster in `artifacts/model.ubj` is enough to score.

## Tests and benchmarks already run

```bash
cd /agent && PYTHONPATH=/agent/backend:/agent/ml /agent/.venv/bin/python -m pytest backend/tests -q
cd /agent/frontend && npx tsc -b --pretty false --noEmit && npx vitest run
```

Latest backend result: 14 passed. Latest frontend result: typecheck clean, 3 passed. Latency numbers are in `docs/LATENCY_BENCHMARK_REPORT.md`. The 50 ms p95 target is met for model inference at every measured batch, and missed for full HTTP scoring at batch 100 (p95 82.2 ms, n=25).

## Documents

The measured write-up is in `docs/`. Start with `docs/README.md`.
