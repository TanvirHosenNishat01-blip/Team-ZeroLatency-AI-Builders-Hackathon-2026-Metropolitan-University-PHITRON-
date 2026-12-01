# FraudPulse AI

**Team LatencyZero · AI Builders Hackathon 2026 · FinTech & Financial Intelligence**

FraudPulse AI is a locally implemented, **cost-sensitive fraud-risk scoring and investigation platform** built on the public ULB credit-card dataset. An XGBoost model returns a risk score before the asynchronous TreeSHAP explanation work begins. The role-based dashboards read metrics from the API; they do not embed static metric values in frontend pages.

> **Demo scope:** This is a fraud-risk **review signal**, not a production payment authorization service or a calibrated fraud-probability estimator. The API may return a decision label such as `APPROVE`, but it does **not** authorize or settle payments. The demo credentials and JWT secret are not production safe.

The original hackathon proposal README is retained at [`docs/hackathon-proposal-readme.md`](docs/hackathon-proposal-readme.md). For implementation documents, begin with [`docs/README.md`](docs/README.md).

## At a glance

| Item | Verified or configured value |
| --- | --- |
| Champion | `xgboost_standard-v1` (XGBoost 2.1.3) |
| Model artifact | `artifacts/model.ubj` (sufficient for scoring) |
| Training approach | No SMOTE; no target label among model features |
| Decision threshold | `0.09999999999999999` (displayed as `0.1000`) |
| Threshold selection | **Validation only**, with false-negative cost 10 and extra-review/false-positive cost 1 |
| Chronological test PR-AUC | `0.760` (validation PR-AUC `0.870`) |
| Full-HTTP batch-1 p95 | `7.18 ms`, from the later 28 Nov 2026 benchmark |
| Investigation queue | Maximum `100` admitted alerts per day |
| Explanations | Asynchronous TreeSHAP; not on the synchronous scoring path |

The results below are a **point-in-time local check** made on **28 November 2026**, evening, **Asia/Dhaka**. They describe the checked machine, not a guaranteed current deployment or an independent external audit.

## Services and access

At the time of the check, the API, Postgres, Redis, and dashboard were already running.

| Component | Address or detail |
| --- | --- |
| API | `http://127.0.0.1:8000` |
| Dashboards | `http://127.0.0.1:5173` |
| Frontend proxy | `/api`, `/health`, and `/ready` forwarded to the API |
| Postgres 16 | `127.0.0.1:5432`; database/user `fraudpulse` |
| Redis 7 | `127.0.0.1:6379` |
| Dataset | Public ULB credit-card CSV, **not** committed to git |

`GET /ready` on both ports returned `ready`, champion `xgboost_standard-v1`, and Redis `ok`.

### Local demo accounts

These accounts are deliberately simple **demo-only** credentials. Do not reuse them or expose this setup as a public production service.

| Role | Email | Password | Menu-visible pages |
| --- | --- | --- | --- |
| Payment operations | `ops@fraudpulse.local` | `demo-ops-pass` | Overview, live transactions, investigations, latency, simulation, research |
| Fraud analyst | `analyst@fraudpulse.local` | `demo-analyst-pass` | Overview, live transactions, investigations, latency, research, explanations |
| ML engineer | `ml@fraudpulse.local` | `demo-ml-pass` | All pages |

**Menu visibility is not the API permission boundary.** The browser filters the menu by role, but the API allows **all authenticated roles** to read transactions, drift, and model metrics. Analyst and ML-engineer roles may update investigation cases; payment operations cannot. Retraining, promotion, rollback, settings writes, the user list, and the audit log are ML-only.

The header switches between **Simple view** (default) and **Advanced view**, saved in this browser's `sessionStorage` under `fp_view`. Advanced adds drift statistics, performance curves/comparisons, and a training-sample explanation list. It does **not** override role-based page access.

Displayed timestamps use **Asia/Dhaka (UTC+6)** and are labeled `Dhaka`; persisted timestamps are UTC.

## Native start (checked machine)

These commands assume the repository is at `/agent`, the virtual environment is `/agent/.venv`, and local PostgreSQL 16 and Redis 7 are installed. They are **machine-specific startup commands**, not a complete fresh-install guide. The services were started natively; the repository's Docker Compose option was **not** executed because Docker was unavailable on the checked machine.

```bash
sudo pg_ctlcluster 16 main start
redis-server --daemonize yes --bind 127.0.0.1 --port 6379
cd /agent/backend && PYTHONPATH=/agent/backend:/agent/ml /agent/.venv/bin/alembic upgrade head
cd /agent/backend && PYTHONPATH=/agent/backend:/agent/ml /agent/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
cd /agent/frontend && npm run dev -- --host 127.0.0.1 --port 5173
```

Run the API and frontend commands in separate terminals. With `AUTO_SEED=true`, an empty database is populated with the three demo users and the champion row. Run `scripts/download_dataset.sh` to obtain the CSV **before retraining**; scoring uses `artifacts/model.ubj` and does not require the CSV.

## Checks executed on 28 November 2026

### Automated tests

**Backend:** 17 pytest tests passed.

```bash
cd /agent && PYTHONPATH=/agent/backend:/agent/ml /agent/.venv/bin/python -m pytest backend/tests -q
```

Coverage included cost math; validation-only threshold selection; no SMOTE and no label leakage into features; TreeSHAP reconstruction; PSI excluding pending labels; authentication; the 100-per-day cap under eight threads; full batch persistence; duplicate transaction handling; rejecting a card `pan` field; delayed labels; investigation notes not creating verified labels; refusal to retrain without mature labels; and promotion followed by rollback to `xgboost_standard-v1`.

**Frontend:** TypeScript typecheck was clean and 6 Vitest tests passed.

```bash
cd /agent/frontend && npx tsc -b --pretty false --noEmit && npx vitest run
```

### Live API smoke and authorization checks

- All three demo logins returned HTTP `200`; unauthenticated overview returned `401`.
- Payment operations and the analyst received `403` on retrain; payment operations received `403` on a settings write; the analyst received `403` on the user list; the ML engineer received `200` on the corresponding authorized access check.
- A **synthetic smoke-test** score with all-zero component features, amount 1 and transaction ID `readme-smoke-115013` returned `APPROVE`, low risk, score approximately `0.0005`, champion `xgboost_standard-v1`, and no queue admission. Reusing the ID returned `409`; sending a body containing `pan` returned `422`.
- Starting overview snapshot: `242` transactions processed, `17/100` investigation slots used, `0` overflow, and model loaded. The smoke score added one approved row without occupying a slot.

These checks demonstrate the behaviors described above on the checked process. They are not a penetration test or certification of security controls.

### Model results and interpretation

The loaded champion's **chronological test-set** metrics were:

| Metric | Test result |
| --- | ---: |
| PR-AUC | `0.760` |
| ROC-AUC | `0.980` |
| Precision | `0.696` |
| Recall | `0.750` |
| Cost under the configured 10:1 rule | `147` |

Validation PR-AUC was `0.870`. The stored decision threshold (`0.09999999999999999`) was chosen on **validation only**; the test set was used for evaluation, not threshold selection. The 10:1 cost rule assigns 10 to a missed fraud (false negative) and 1 to an unnecessary review (false positive). These are **dataset evaluation figures**, not measured financial losses in a deployed bank.

### Drift and delayed-label status

- **Tier 1:** Feature-distribution shift significant; recommendation `watch`; confirmed concept drift `false`; automatic replacement `false`.
- **Tier 2, simulation cohort:** `240` mature labels, `0` pending, degradation `false`, PR-AUC `0.964`, and cost `30`.

**Do not conflate these results.** Tier-1 feature drift does not by itself prove model-performance degradation or concept drift. The simulation-cohort PR-AUC of `0.964` is **not** the chronological test PR-AUC of `0.760`.

## Measured latency

The **later** run is documented in [`docs/FINAL_ENGINEERING_AUDIT.md`](docs/FINAL_ENGINEERING_AUDIT.md). [`docs/LATENCY_BENCHMARK_REPORT.md`](docs/LATENCY_BENCHMARK_REPORT.md) describes an **earlier, separate** run; do not average them.

Full HTTP latency, `n=200`, stored on **28 November 2026 at 16:43 Asia/Dhaka**; observed failure rate `0`. Target: **p95 below 50 ms**.

| Batch size | p95 | p99 | p95 vs 50 ms target |
| --- | ---: | ---: | --- |
| 1 | `7.18 ms` | `7.81 ms` | Inside |
| 10 | `9.43 ms` | `10.33 ms` | Inside |
| 50 | `17.52 ms` | `32.77 ms` | Inside |
| 100 | `27.96 ms` | `83.79 ms` | Inside |

**Important latency limitation:** Batch 100 had p99 `83.79 ms` and max `90.60 ms`. Four overlapping HTTP batch-10 calls produced group wall p95 `104.56 ms`. Thus all measured **per-configuration p95 values** met the 50 ms target, but **not every request** completed within 50 ms, and concurrent load can take longer. The synchronous scoring response is separated from asynchronous TreeSHAP generation.

## Documentation

Start with [`docs/README.md`](docs/README.md), then see:

- [`docs/FINAL_ENGINEERING_AUDIT.md`](docs/FINAL_ENGINEERING_AUDIT.md) — later engineering and latency evidence.
- [`docs/FINAL_UI_UX_REFINEMENT_REPORT.md`](docs/FINAL_UI_UX_REFINEMENT_REPORT.md) — UI/UX refinements.
- [`docs/FINAL_PREMIUM_UI_UX_REPORT.md`](docs/FINAL_PREMIUM_UI_UX_REPORT.md) — final visual work.
- [`docs/REQUIREMENT_TRACEABILITY.md`](docs/REQUIREMENT_TRACEABILITY.md) — requirements mapped to implementation/evidence.
- [`docs/hackathon-proposal-readme.md`](docs/hackathon-proposal-readme.md) — original hackathon proposal README (historical scope).

## Known limits / not production-ready

- The JWT secret and three credentials are intentionally obvious **demo values**; replace them before any broader exposure.
- This prototype is **not a PCI-DSS control set** or a complete payment-authorization integration.
- The rate limiter is `300 requests/minute` **within one process**; it is not presented as a distributed limit.
- LightGBM **was not trained**; MLflow **is not connected**; Docker Compose **was not tested** on this machine.
- The ULB credit-card CSV is not in git. Training/retraining requires downloading it first.
- Risk scores are **not calibrated fraud probabilities**, and reported dataset performance does not by itself establish production performance on another institution's transaction stream.

---

**Evidence boundary:** Metrics, checks and running status in this README are the reported observations from the local 28 November 2026 verification, not ongoing live guarantees. The hackathon proposal is preserved separately so planned ideas are not mistaken for implemented functionality.
