# Model training

Trained 28 November 2026, 15:03 Asia/Dhaka (`2026-11-28T09:03:31Z`). Hardware: Linux, 4 CPUs, Python 3.12.3, XGBoost 2.1.3, scikit-learn 1.5.2. Seed 42. No resampling.

## Variants

| Fit | scale_pos_weight | Wall seconds | Notes |
| --- | --- | --- | --- |
| Dummy prior | — | 0.008 | Constant training prevalence |
| Logistic regression, balanced | class_weight balanced | 0.221 | Threshold left at 0.5 |
| Random forest, balanced | class_weight balanced | 15.256 | Threshold left at 0.5 |
| XGBoost standard | 1 | 0.993 | Selected family |
| XGBoost cost-sensitive | 541.645 (train negatives / positives) | 1.221 | Not selected |

The standard booster used `hist`, `max_depth` 5, learning rate 0.08, subsample 0.8, `colsample_bytree` 0.8, `min_child_weight` 5, `reg_lambda` 1, early stopping on validation `aucpr` with patience 40, and a cap of 400 trees. It stopped at best iteration 69. Trees fit before the trim: 110. Trees kept: 70. The saved booster is the slice `[:best_iteration+1]`. An unsliced booster does not match scikit-learn's `predict`, which honors `best_iteration`. After the slice, the two agree.

`scale_pos_weight` changes the loss. The scores are not frequencies, so the Bayes cut `fp / (fn + fp) = 1/11 ≈ 0.0909` is recorded and not used. On validation that unused cut cost 91, against 89 at the searched threshold.

## Selection

Among the two XGBoost variants, the higher validation PR-AUC (average precision) wins. A gap under `1e-4` would have preferred the cost-sensitive variant. That did not happen.

| Variant | Validation PR-AUC |
| --- | --- |
| Standard | 0.869925 |
| Cost-sensitive | 0.846857 |

The operating threshold minimizes `10 * FN + 1 * FP` on validation scores only. The search landed on `0.09999999999999999`. Validation cost there is 89 (TP 47, FP 9, FN 8, TN 42,495), versus 140 at 0.5. The threshold was recomputed from `artifacts/validation_scores.npz` and matched.

Test metrics were computed after the choice and were not an input. Logistic regression and random forest are baselines. They are not deployed, because the explanation path needs the booster.

LightGBM was not trained. MLflow was not used. The experiment log is `experiments/experiment_log.json`. The champion files are `artifacts/model.ubj`, `artifacts/preprocessor.json`, `artifacts/model_meta.json`, and `artifacts/current.json`.
