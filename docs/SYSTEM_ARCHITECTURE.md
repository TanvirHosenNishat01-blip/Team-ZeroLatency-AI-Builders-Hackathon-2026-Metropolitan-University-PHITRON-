# System architecture

FraudPulse has four layers, matching the proposal diagram: a scoring request, an authorization decision, an asynchronous explanation queue, and a drift sentinel that cannot replace the model.

```
transaction
  -> validate (unknown fields rejected)
  -> scale with the training preprocessor
  -> XGBoost probability
  -> risk band and recommendation
  -> one database transaction: prediction, optional alert, daily counter
  -> HTTP response
  -> only then, if the score was admitted: TreeSHAP job
```

The score handler does not import SHAP. A test replaces `explain_row` with a function that raises, then scores a batch, and the request still returns 200.

## Decision bands

The only tuned number is the decision threshold, chosen on validation cost. The other two cuts are fixed multiples of that threshold.

| Score | Band | Recommendation | Queue |
| --- | --- | --- | --- |
| below `0.5 * threshold` | low | APPROVE | no |
| up to the threshold | medium | REVIEW | no |
| up to `min(0.99, max(threshold + 0.15, 2 * threshold))` | high | REVIEW | yes |
| above that | critical | DECLINE | yes |

With the champion threshold near 0.10, review starts at 0.05 and critical starts at 0.25. Medium review is not a positive decision in the 10:1 cost. Only scores at or above the threshold count as predicted fraud.

## Daily cap

The cap is 100 admissions per operational date. The date uses the configured IANA zone (default UTC). The counter row is inserted and then locked in the same transaction as the alert. A concurrent test submitted 160 high-risk rows from 8 threads and finished at exactly 100 alerts and 60 overflow rows. Overflow is a separate table. Active alerts are not deleted to make room. A stream cannot know the final top 100 of a day that has not ended, so the queue is first-come among high-risk scores, then ranked by score for display.

Benchmark traffic (`source=benchmark`) does not take a queue slot. The public score schema has no `source` field, so a client cannot mark itself as a benchmark.

## Explanations

After commit, an admitted row is inserted as `queued`. An in-process poller (`EXPLAIN_POLLER`, default true) and an RQ worker (`python -m app.workers.explain_worker`) both claim with `UPDATE ... WHERE status='queued' RETURNING`, so only one worker wins. Failure sets the row back to `queued` until 5 attempts, then `failed`. The alert is not deleted. Redis being down leaves the row queued in Postgres. The ready endpoint stays ready and says Redis is degraded.

Both TreeSHAP methods run in margin (log-odds) space: `tree_path_dependent` and `interventional` on a fixed background of 300 training rows. Reason codes require a present feature and an absolute contribution above `1e-4`. Labels are technical. The disclaimer says attribution is not causal.

## Drift and retrain

Tier 1 is PSI and two-sample KS on the latest non-benchmark window (800 rows, or fewer if that is all there is; under 40 rows the status is `unknown`). PSI bins come from the reference only. Empty bins are smoothed and renormalized. That correction is not evidence. Bands are the usual heuristics: under 0.10 stable, 0.10 to 0.25 moderate, above 0.25 significant. A feature KS flag requires Benjamini-Hochberg rejection at alpha 0.01 and a statistic of at least 0.05.

Tier 2 uses labels with `mature_at <= now` only. Pending labels are excluded and are not treated as legitimate. Degradation is a PR-AUC drop of at least 0.05 against the champion's benchmark test PR-AUC, or a decision cost at least 1.25 times the benchmark test cost. The combination never sets `concept_drift_confirmed` and never promotes a model.

Retrain is a human action. Promote requires an acknowledgement when the candidate is weaker on validation PR-AUC, and another when the training rows are not the benchmark split. Rollback restores an archived champion, including `artifacts/current.json`.

## Processes on this machine

PostgreSQL 16 and Redis 7.0.15 were started without systemd (`pg_ctlcluster`, `redis-server --daemonize`). The API is uvicorn. The UI is Vite on port 5173, proxying `/api`, `/health`, and `/ready` to port 8000. MLflow was not installed. LightGBM was not trained.
