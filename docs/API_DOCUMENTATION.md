# API

Base URL `http://127.0.0.1:8000`. JSON. Unknown fields are rejected with 422. Authorization is `Bearer` after `POST /api/v1/auth/login`.

Health: `GET /health`, `GET /ready`. Ready requires the database and a loaded model. Redis down is degraded, and the process still reports ready.

## Who can call what

| Area | payment_ops | fraud_analyst | ml_engineer |
| --- | --- | --- | --- |
| Login, score, list transactions, stream | yes | yes | yes |
| Read alerts | yes | yes | yes |
| Patch an alert, post a label | no | yes | yes |
| Explanations | no | yes | yes |
| Drift, metrics, governance, users, benchmarks, retrain, promote, rollback, settings | no | no | yes |
| Start or stop a simulation | yes | no | yes |

## Scoring

`POST /api/v1/transactions/score` and `POST /api/v1/transactions/score-batch`.

Body fields: `external_id`, `amount`, `event_time` (optional), `dataset_time_seconds`, `components` (length 28), `channel`. There is no PAN, CVV, or `source`. A duplicate `external_id` is 409 on the single endpoint and a per-item error inside a batch (the batch HTTP status stays 200). The response includes `fraud_score`, `risk_level`, `recommendation`, `threshold`, `model_version`, `scoring_latency_ms`, `admitted_to_queue`, and `overflow`.

`GET /api/v1/transactions` lists recent rows. `GET /api/v1/transactions/stream` is server-sent events. The browser uses `fetch` with the Authorization header, because `EventSource` cannot set one.

## Investigations and labels

`GET /api/v1/alerts`, `GET /api/v1/alerts/{id}`, `PATCH /api/v1/alerts/{id}` with `status` and an optional `note`. Statuses: New, Under Investigation, Confirmed Fraud, Legitimate Transaction, Escalated, Closed. Confirmed fraud here is an analyst status. It is not a verified label.

`POST /api/v1/labels` writes a verified label. `GET /api/v1/explanations/{transaction_id}` returns the queued, running, ready, or failed payload.

## Drift, models, settings

`GET /api/v1/drift/status`, `GET /api/v1/drift/history`.

`GET /api/v1/models`, `GET /api/v1/models/metrics`.

`POST /api/v1/models/retrain` with `reason`, `max_rounds`, and `use_benchmark_training_set`. Without the benchmark flag, retrain requires at least 20 mature labels, at least 5 fraud and 5 legitimate, and both classes on both sides of a chronological 75/25 cut. Otherwise 409.

`POST /api/v1/models/{id}/promote` requires `acknowledge_weaker_candidate` when validation PR-AUC does not beat the champion, and `acknowledge_different_population` when the rows were not the benchmark split.

`POST /api/v1/models/{id}/rollback` only from `archived`.

`GET` and `PATCH /api/v1/settings`. `daily_alert_cap` cannot exceed 100. `POST /api/v1/settings/retune-threshold` searches `artifacts/validation_scores.npz` only.

## Operations

`POST /api/v1/benchmarks/latency` runs the in-process benchmark and stores it. `GET` lists the rows.

`POST /api/v1/simulation/start`, `POST /api/v1/simulation/stop`, `GET /api/v1/simulation/status`.

Scenarios: `baseline`, `covariate_shift` (V1–V4 += 2), `conditional_drift` (a legitimate row with V14 < -2.5 is released as fraud; features unchanged), `benchmark_replay` (earliest pool order, prevalence ignored). Modes: `live` and `offline_replay`. Volume is at most 2,000. Prevalence is a control. The default 0.08 is far above the dataset rate and must be described as elevated.

`GET /api/v1/analytics/overview`, `GET /api/v1/audit`, `GET /api/v1/users`, `POST /api/v1/users`, `GET /api/v1/roles`.

Errors use `{ "error": { "code", "message" } }`. Unhandled exceptions return 500 without a stack trace. Login is limited to 20 attempts a minute and the API to 300 a minute, in memory, in this process. Tests raise that ceiling.
