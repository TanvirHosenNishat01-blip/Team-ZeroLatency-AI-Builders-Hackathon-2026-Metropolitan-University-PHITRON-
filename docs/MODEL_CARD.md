# Model card

| Field | Value |
| --- | --- |
| Name | `xgboost_standard-v1` |
| Algorithm | XGBoost 2.1.3, `hist`, 70 trees |
| Training weight | `scale_pos_weight = 1` |
| Decision threshold | 0.10, from validation cost `10*FN + FP` |
| Primary metric | PR-AUC, defined as average precision |
| Intended use | Demo scoring of the public ULB feature layout |
| Out of scope | Payment authorization, cardholder identity, PCI-DSS |

## Measured performance

Validation, used for selection: PR-AUC 0.869925, decision cost 89 at the chosen threshold, 140 at 0.5. Support: 55 frauds, 42,504 legitimate.

Test, not used for selection: PR-AUC 0.759771, ROC-AUC 0.980382, precision 0.696429, recall 0.750000, F1 0.722222, F2 0.738636, MCC 0.722367, FPR 0.000400, FNR 0.250. Confusion: TN 42,490, FP 17, FN 13, TP 39. Decision cost 147, versus 172 at threshold 0.5. Precision@100 0.400 (40 of 100). Recall@100 0.769 (40 of 52). Support: 52 frauds, 42,507 legitimate.

## Features and explanations

31 inputs: standardized `log1p(amount)`, hour sine, hour cosine, and `V1`–`V28`. Global mean absolute TreeSHAP on 40 training rows, background 300, margin space, is led by V14 (0.765), V4 (0.297), V17 (0.240), V10 (0.230), and V12 (0.150). Those names are anonymized components. They are not merchant or cardholder attributes. Attributions are not causes.

## Limits

Fifty-two test frauds make precision and recall noisy. The test-set random forest at threshold 0.5 had a lower decision cost (138) and a PR-AUC of 0.760051. It lost on validation PR-AUC (0.862203 versus 0.869925) and cannot serve the TreeSHAP path, so it was not deployed and was not retuned after the test numbers were seen. Scores from a weighted booster would not be calibrated frequencies. This booster was not weighted, and the threshold was still searched rather than taken from the Bayes formula.
