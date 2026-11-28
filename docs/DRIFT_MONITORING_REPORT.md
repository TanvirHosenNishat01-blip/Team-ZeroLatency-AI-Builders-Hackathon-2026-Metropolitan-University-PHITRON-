# Drift monitoring

Reading taken 28 November 2026, about 15:25 Asia/Dhaka, after two labeled simulations and one extra scored fraud. Window: 241 non-benchmark transactions. Reference: 8,000 training rows already transformed, in `artifacts/reference_drift.npz`.

## Tier 1

Status `significant`. Recommendation `watch`. Score PSI 3.747 (band significant). Score KS statistic 0.335, p-value about 7.0e-24. Max feature PSI 9.410 on `hour_cos`. KS flags: 20 features.

Largest feature PSI values:

| Feature | PSI | Band | Note |
| --- | --- | --- | --- |
| hour_cos | 9.410 | significant | 6 empty current bins |
| hour_sin | 8.517 | significant | 5 empty current bins |
| V2 | 1.385 | significant | shift scenario adds 2 to V1–V4 |
| V1 | 1.138 | significant | same |
| V4 | 0.688 | significant | same |
| log_amount | 0.064 | stable | KS not flagged after BH |

The hour features move because the simulation replays later `Time` values from the test pool against a training-window reference. Several hour bins are empty in the current window. Empty bins are smoothed and the distribution is renormalized. That continuity correction inflates PSI and is not, by itself, evidence of a new fraud process. V1, V2, and V4 moved because the second simulation was `covariate_shift`, which adds 2 to V1–V4 and says so in the run config. V3 was moderate (PSI 0.217) under the same injection.

`concept_drift_confirmed` is false. `auto_replace` is false. The statement stored with the reading: unlabeled covariate or score shift is suspected from PSI/KS, and conditional drift is not confirmed because the mature labels do not meet the degradation rule.

## Tier 2

Pending labels: 0. Mature labels: 240, of which 18 are fraud. Cohort source: simulation. PR-AUC 0.964, recall 0.833, decision cost 30 (TP 15, FP 0, FN 3, TN 222). Degradation flag: false.

This cohort is not the benchmark test. Prevalence was set to 0.12 and then 0.05 in the two runs, against a natural test rate near 0.12 percent. A higher PR-AUC here does not mean the model improved, and the comparison that would flag degradation is against the benchmark test PR-AUC of 0.760 and the benchmark test cost of 147. The rule is a drop of at least 0.05 PR-AUC or a cost at least 1.25 times 147. Neither fired. Pending labels are excluded. They are not counted as legitimate.

The sentinel writes a history row when the status or the recommendation changes, and otherwise at most every 15 minutes. An earlier 20-second interval was recording one row per dashboard poll. That interval was lengthened after the walkthrough showed three identical `significant / watch` rows a minute apart.

A window under 40 rows returns status `unknown` and recommendation `hold`. The API test covers that path and asserts `concept_drift_confirmed` is false.
