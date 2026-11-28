# Experimental results

PR-AUC is average precision. Cost is `10 * FN + 1 * FP`. The selected row is the only one whose threshold was searched, and the search used validation scores. Every other operating point in this table is 0.5, except the cost-sensitive XGBoost row that shows its own validation-cost threshold (0.74) and is not selected.

| Model | Val PR-AUC | Test PR-AUC | Test ROC-AUC | Test precision | Test recall | Test cost |
| --- | --- | --- | --- | --- | --- | --- |
| Dummy prior | 0.001292 | 0.001222 | 0.5000 | 0.0000 | 0.0000 | 520 |
| Logistic, balanced, t=0.5 | 0.808943 | 0.692254 | 0.9771 | 0.0202 | 0.8846 | 2,287 |
| Random forest, balanced, t=0.5 | 0.862203 | 0.760051 | 0.9809 | 0.8298 | 0.7500 | 138 |
| XGBoost standard, t=0.5 | 0.869925 | 0.759771 | 0.9804 | 0.9459 | 0.6731 | 172 |
| XGBoost standard, validation-cost threshold | 0.869925 | 0.759771 | 0.9804 | 0.6964 | 0.7500 | 147 |
| XGBoost cost-sensitive, t=0.5 | 0.846857 | 0.751204 | 0.9728 | 0.4194 | 0.7500 | 184 |
| XGBoost cost-sensitive, its validation-cost threshold 0.74 | 0.846857 | 0.751204 | 0.9728 | 0.6610 | 0.7500 | 150 |

The selected model is the fifth row. Selection used the validation PR-AUC gap (0.869925 versus 0.846857) and then the validation cost (89 versus 140 at 0.5). The test cost of 147 was not part of that choice.

On the test split, random forest's cost of 138 is lower than 147, and its PR-AUC is 0.0003 higher. That is a real result. It is also a single chronological slice with 52 frauds, the forest was not given a validation-cost threshold, and it is not the deployed model. Retuning it after seeing the test table would leak the test set into the choice.

The cost-sensitive booster, trained with `scale_pos_weight` 541.645, is worse on validation PR-AUC. Its own cost-minimizing threshold is 0.74, not 0.10, which is what happens when the loss is reweighted and the scores are no longer on the same scale. Validation cost at the unused Bayes cut 0.0909, applied to the unweighted scores, was 91.

Curves, the confusion matrix, the threshold-cost plot, and the comparison chart are files under `reports/figures/`. The same curves are served by `GET /api/v1/models/metrics` and drawn on the performance page. The performance page samples those curves for the axes. The underlying metrics are the table above.
