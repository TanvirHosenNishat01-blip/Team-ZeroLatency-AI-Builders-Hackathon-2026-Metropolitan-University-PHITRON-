# Deployment

The path that was actually started on this machine is native. Compose files are in the repo so the same topology can be booted elsewhere. `docker` is not installed here, so compose was not executed and is not a verified deployment.

## Native, as run

PostgreSQL 16 and Redis 7 were installed with apt. systemd refused to start them (`policy-rc.d`), so they were started directly:

```bash
sudo pg_ctlcluster 16 main start
redis-server --daemonize yes --bind 127.0.0.1 --port 6379
```

Role and databases, created once:

```bash
sudo -u postgres psql -c "CREATE USER fraudpulse WITH PASSWORD 'fraudpulse';"
sudo -u postgres psql -c "CREATE DATABASE fraudpulse OWNER fraudpulse;"
sudo -u postgres psql -c "CREATE DATABASE fraudpulse_test OWNER fraudpulse;"
```

Schema, from `backend/` so Alembic finds its folder:

```bash
cd /agent/backend
PYTHONPATH=/agent/backend:/agent/ml /agent/.venv/bin/alembic upgrade head
```

The same command against `fraudpulse_test` is what the tests expect (`DATABASE_URL` is set in `backend/tests/conftest.py`).

API and UI:

```bash
cd /agent/backend && PYTHONPATH=/agent/backend:/agent/ml /agent/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
cd /agent/frontend && npm install && npm run dev -- --host 127.0.0.1 --port 5173
```

Python dependencies are pinned in `backend/requirements.txt` and installed in `/agent/.venv`. Copy `.env.example` to `.env` only if you need to override the defaults in `backend/app/core/config.py`. The defaults already point at `127.0.0.1`.

An optional RQ worker, if the API poller is turned off:

```bash
cd /agent/backend && EXPLAIN_POLLER=false PYTHONPATH=/agent/backend:/agent/ml /agent/.venv/bin/python -m app.workers.explain_worker
```

With the default `EXPLAIN_POLLER=true`, the API process drains the queue itself. That is how the demo explanations reached `ready`.

## Compose, not executed here

`docker-compose.yml` defines postgres, redis, the API, a worker, and an nginx frontend on port 8080. Images are `docker/backend.Dockerfile` and `docker/frontend.Dockerfile`. The API container runs `alembic upgrade head` then uvicorn, with `EXPLAIN_POLLER=false`, and the worker runs `python -m app.workers.explain_worker`.

```bash
docker compose up --build
```

Do not treat that command as something this machine completed.

## Scripts

| Script | Purpose |
| --- | --- |
| `scripts/download_dataset.sh` | Download the CSV and check the SHA-256 |
| `scripts/train.sh` | Retrain from the CSV. This replaces the champion numbers. |
| `scripts/migrate.sh` | `alembic upgrade head` |
| `scripts/start_api.sh` | uvicorn on port 8000 |
| `scripts/start_web.sh` | Vite on port 5173 |
| `scripts/test.sh` | Backend pytest |
| `scripts/benchmark_http.py` | HTTP latency into `latency_benchmarks` |
| `scripts/windows/*.ps1` | The same steps for PowerShell |

Retraining is optional. `artifacts/model.ubj` is the booster that produced the numbers in these documents.
