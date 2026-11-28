# Explainable AI

TreeSHAP 0.46.0, `model_output="raw"`, which is the margin in log-odds. It is not on the score path. The handler enqueues after the database commit. A unit test monkeypatches `explain_row` to raise and still receives a normal score response.

## Agreement of the two methods

Compared on 40 training rows with a background of 300. Both reconstructions use the same margin.

| Check | Result |
| --- | --- |
| Mean cosine, path-dependent vs interventional | 0.957118 |
| Mean Pearson | 0.953762 |
| Max absolute path reconstruction error | 1.579e-6 |
| Max absolute interventional reconstruction error | 1.086e-6 |
| Wall time for that summary | 0.694 s |

Global mean absolute contribution, path-dependent, same background: V14 0.765, V4 0.297, V17 0.240, V10 0.230, V12 0.150, then V7, V11, standardized log amount, and smaller components. The labels in the product are "Anonymized PCA component Vn", "Standardized log1p(amount)", and the hour sine and cosine. There is no mapping onto merchant, country, or cardholder behavior, because the public file does not contain one.

## Live case

The demo scored the first simulation-pool row as `demo-fraud-1`. The API returned score 0.9665, critical, DECLINE, and the explanation worker reached `ready`. The dashboard showed a path-dependent V14 contribution of 4.365, cosine 0.972 and Pearson 0.969 against the interventional explanation, and an interventional reconstruction error of 8.3e-7, on the same 300-row background. That is one transaction, not the summary above.

Reason codes are emitted only when the feature was present and the absolute contribution is above 1e-4. The page states that the values are attributions in margin space, not causal effects and not evidence of intent.

## Failure behavior

The claim is `UPDATE ... WHERE status='queued' RETURNING`. A forced worker exception puts the row back to `queued` and leaves the alert in place. After five failures the status becomes `failed`. The row is not dropped. If Redis is down, the enqueue fails and the Postgres row stays `queued`. The in-process poller still drains it when `EXPLAIN_POLLER` is true.
