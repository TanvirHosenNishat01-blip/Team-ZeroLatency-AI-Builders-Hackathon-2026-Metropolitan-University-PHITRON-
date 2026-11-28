# Security report

This is a local demo. It is not a PCI-DSS certification and it does not authorize payments. The schema refuses extra fields, so a client that sends `pan` or `cvv` gets 422. Those columns do not exist.

## What is in place

| Control | Implementation |
| --- | --- |
| Passwords | bcrypt, cost 12. The three accounts use published demo passwords. |
| Tokens | JWT HS256. The demo secret is `demo-only-not-a-production-secret`. Tests override it. |
| Authorization | Role checks on every route in the table in the API document. A payment-ops token cannot patch an alert, read explanations, or retrain. |
| Input | Pydantic `extra=forbid`. Component vectors must be length 28. The daily cap cannot be set above 100. |
| Duplicates | Unique `external_id` per submission, 409 or a per-item batch error. |
| Database | SQLAlchemy parameter binding. The admission counter is locked in the scoring transaction. |
| Errors | Generic handler returns 500 without the traceback. Starlette HTTP errors keep their status. |
| Headers | A small security-header middleware is installed. CORS allows `localhost:5173` and `127.0.0.1:5173`. |
| Rate limit | In-process, 300 API requests a minute and 20 logins. It does not coordinate across processes. |
| Audit | Governance, investigation edits, and simulation starts are written. Individual scores are the predictions table, not the audit log. |
| Secrets in the repo | `.env` is gitignored. `.env.example` has the demo values only. |

## What a review should not assume

The rate limit resets when the process restarts and is not shared with a second worker. The JWT secret is in the example file on purpose so the demo boots, and it must be replaced before any shared deployment. Demo passwords are in the seed and in the README. The in-process explainer runs inside the API process when `EXPLAIN_POLLER` is true, so a poisoned model file would run there. The model file is the one this training run wrote. There is no network call to a paid model API on the score path.

The concurrent cap test is the strongest check that was actually run: 160 high-risk submissions, 8 threads, exactly 100 alerts and 60 overflow rows, with no alert deleted.
