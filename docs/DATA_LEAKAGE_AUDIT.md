# Data leakage audit

Checked in the training pipeline, the saved metadata, and `backend/tests/test_ml.py`.

| Control | Result |
| --- | --- |
| `Class` excluded from features | Yes. The feature list is amount, hour cycle, and V1–V28. |
| Post-authorization or chargeback fields | None exist in the public file, and none are joined in. |
| Scaler | Mean and standard deviation of `log1p(amount)` fit on the training split only. A test row at the training mean scales to 0. |
| Split | Chronological on `Time`. Not a random or stratified shuffle. |
| Duplicate model vectors across splits | Overlap counts are 0, 0, and 0. |
| SMOTE or synthetic minority rows | Not used. The training code and the tests reject it. |
| Threshold | Minimized on validation scores. Recomputed from `artifacts/validation_scores.npz` and matched. Test curves are stored and labeled as not used for selection. |
| Test-set retuning | Not done. The random forest's lower test cost was left as a reported result. |
| Simulation labels | Written after the score, from `artifacts/sim_pool_labels.npy`. The scorer does not read that file. `conditional_drift` can change the released label. It does not change the features sent to the model. |
| Analyst status | A note and a status change do not insert a verified label. Covered by test. |
| Pending labels | Excluded from tier 2. A fixture with 12 pending labels and no mature rows is not a degradation. |
| Explanation features | Not computed inside the score function. |

The first five test-row scores are stored in the model metadata with `label_withheld_from_scorer: true`. A test rescores the raw rows through `predict_proba` (which applies the preprocessor once) and matches those fixtures with absolute difference 0. Scoring a pre-transformed matrix would apply the scaler twice. That mistake was found and removed from the test.

What this audit does not prove: that a future feature built from a chargeback feed would stay clean, or that the 52-fraud test slice is a stable estimate.
