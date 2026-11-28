"""Shared feature definitions. PCA component names stay technical on purpose."""

from __future__ import annotations

V_COLUMNS = [f"V{i}" for i in range(1, 29)]
RAW_COLUMNS = ["Time", "V1", "V2", "V3", "V4", "V5", "V6", "V7", "V8", "V9", "V10", "V11", "V12", "V13", "V14", "V15", "V16", "V17", "V18", "V19", "V20", "V21", "V22", "V23", "V24", "V25", "V26", "V27", "V28", "Amount", "Class"]
FEATURE_NAMES = ["log_amount", "hour_sin", "hour_cos", *V_COLUMNS]

FEATURE_LABELS = {
    "log_amount": "Standardized log1p(amount)",
    "hour_sin": "Hour-of-day sine",
    "hour_cos": "Hour-of-day cosine",
}
for _i in range(1, 29):
    FEATURE_LABELS[f"V{_i}"] = f"Anonymized PCA component V{_i}"

# Public mirror of the ULB MLG credit-card fraud dataset. Kaggle requires a login.
DATASET_URL = "https://storage.googleapis.com/download.tensorflow.org/data/creditcard.csv"
DATASET_NAME = "ULB MLG Credit Card Fraud Detection"
SEED = 42
DEFAULT_FN_COST = 10.0
DEFAULT_FP_COST = 1.0
SHAP_OUTPUT_SPACE = "margin_log_odds"
SHAP_DISCLAIMER = (
    "TreeSHAP values are attributions in the model's margin (log-odds) space, "
    "not causal effects and not evidence of customer intent. V1–V28 are anonymized "
    "principal components from the public dataset; they have no recoverable "
    "cardholder, merchant, or behavior meaning."
)
