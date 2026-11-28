"""Exact TreeSHAP on the trimmed booster, off the authorization path.

Both explanations are in margin (log-odds) space. tree_path_dependent uses the
tree's internal cover. interventional uses a finite background sample, so it is
exact for that background and an estimate of the full-population interventional
values. They are attributions, not causes.
"""

from __future__ import annotations

import numpy as np
import xgboost as xgb

from fraudpulse.constants import FEATURE_LABELS, FEATURE_NAMES, SHAP_DISCLAIMER, SHAP_OUTPUT_SPACE

REASON_EPS = 1e-4


def _booster_margin(booster: xgb.Booster, row: np.ndarray) -> float:
    matrix = xgb.DMatrix(np.asarray(row, dtype=float).reshape(1, -1), feature_names=list(FEATURE_NAMES))
    return float(booster.predict(matrix, output_margin=True)[0])


def _correlation(a: np.ndarray, b: np.ndarray) -> float | None:
    if np.std(a) < 1e-12 or np.std(b) < 1e-12:
        return None
    return float(np.corrcoef(a, b)[0, 1])


def _cosine(a: np.ndarray, b: np.ndarray) -> float | None:
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom < 1e-12:
        return None
    return float(np.dot(a, b) / denom)


def reason_codes(shap_values: np.ndarray, present: np.ndarray | None = None, limit: int = 8) -> dict:
    if present is None:
        present = np.ones(len(FEATURE_NAMES), dtype=bool)
    positive = []
    negative = []
    for index, name in enumerate(FEATURE_NAMES):
        if not bool(present[index]):
            continue
        contribution = float(shap_values[index])
        if contribution > REASON_EPS:
            bucket = positive
        elif contribution < -REASON_EPS:
            bucket = negative
        else:
            continue
        bucket.append(
            {
                "feature": name,
                "label": FEATURE_LABELS[name],
                "contribution": contribution,
                "direction": "increases_fraud_log_odds" if contribution > 0 else "decreases_fraud_log_odds",
            }
        )
    positive.sort(key=lambda item: -item["contribution"])
    negative.sort(key=lambda item: item["contribution"])
    return {"positive": positive[:limit], "negative": negative[:limit], "epsilon": REASON_EPS}


def explain_row(booster: xgb.Booster, row: np.ndarray, background: np.ndarray) -> dict:
    import shap

    row = np.asarray(row, dtype=float).reshape(1, -1)
    margin = _booster_margin(booster, row)
    path_explainer = shap.TreeExplainer(booster, feature_perturbation="tree_path_dependent", model_output="raw")
    path_values = np.asarray(path_explainer.shap_values(row), dtype=float).reshape(-1)
    path_base = float(np.asarray(path_explainer.expected_value).reshape(-1)[0])
    interventional = shap.TreeExplainer(
        booster,
        data=np.asarray(background, dtype=float),
        feature_perturbation="interventional",
        model_output="raw",
    )
    inter_values = np.asarray(interventional.shap_values(row), dtype=float).reshape(-1)
    inter_base = float(np.asarray(interventional.expected_value).reshape(-1)[0])
    path_gap = abs(float(path_values.sum() + path_base) - margin)
    inter_gap = abs(float(inter_values.sum() + inter_base) - margin)
    present = np.isfinite(row.reshape(-1))
    return {
        "output_space": SHAP_OUTPUT_SPACE,
        "disclaimer": SHAP_DISCLAIMER,
        "margin": margin,
        "tree_path_dependent": {
            "base_value": path_base,
            "values": [float(value) for value in path_values],
            "reconstruction_abs_error": path_gap,
            "reason_codes": reason_codes(path_values, present),
        },
        "interventional": {
            "base_value": inter_base,
            "values": [float(value) for value in inter_values],
            "reconstruction_abs_error": inter_gap,
            "background_rows": int(len(background)),
            "reason_codes": reason_codes(inter_values, present),
        },
        "comparison": {
            "pearson": _correlation(path_values, inter_values),
            "cosine": _cosine(path_values, inter_values),
            "same_output_space": True,
            "output_space": SHAP_OUTPUT_SPACE,
        },
        "feature_names": list(FEATURE_NAMES),
    }


def global_mean_abs(booster: xgb.Booster, rows: np.ndarray) -> dict:
    import shap

    explainer = shap.TreeExplainer(booster, feature_perturbation="tree_path_dependent", model_output="raw")
    values = np.asarray(explainer.shap_values(rows), dtype=float)
    means = np.mean(np.abs(values), axis=0)
    order = np.argsort(-means)
    ranked = [
        {"feature": FEATURE_NAMES[int(index)], "label": FEATURE_LABELS[FEATURE_NAMES[int(index)]], "mean_abs_shap": float(means[int(index)])}
        for index in order
    ]
    return {"rows": int(len(rows)), "output_space": SHAP_OUTPUT_SPACE, "method": "tree_path_dependent", "ranked": ranked}
