"""Evaluation metrics. PR-AUC is average precision, the primary selection metric."""

from __future__ import annotations

import numpy as np
from sklearn.metrics import (
    average_precision_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    fbeta_score,
    matthews_corrcoef,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
    precision_recall_curve,
)

from fraudpulse.cost import decision_cost, predict_at_threshold


def _safe_auc(y_true: np.ndarray, proba: np.ndarray) -> float | None:
    y_true = np.asarray(y_true).astype(int)
    if len(np.unique(y_true)) < 2:
        return None
    return float(roc_auc_score(y_true, proba))


def _safe_ap(y_true: np.ndarray, proba: np.ndarray) -> float | None:
    y_true = np.asarray(y_true).astype(int)
    if len(np.unique(y_true)) < 2:
        return None
    # Average precision is the sample estimate of area under the precision-recall curve.
    return float(average_precision_score(y_true, proba))


def precision_recall_at_k(y_true: np.ndarray, proba: np.ndarray, k: int = 100) -> dict[str, float | int | None]:
    y_true = np.asarray(y_true).astype(int)
    proba = np.asarray(proba, dtype=float)
    k_eff = int(min(k, len(y_true)))
    if k_eff == 0:
        return {"k": k, "k_effective": 0, "precision_at_k": None, "recall_at_k": None, "positives_in_top_k": 0}
    order = np.argsort(-proba, kind="mergesort")[:k_eff]
    hits = int(np.sum(y_true[order] == 1))
    total_pos = int(np.sum(y_true == 1))
    precision = hits / k_eff
    recall = (hits / total_pos) if total_pos else None
    return {
        "k": k,
        "k_effective": k_eff,
        "precision_at_k": float(precision),
        "recall_at_k": None if recall is None else float(recall),
        "positives_in_top_k": hits,
        "total_positives": total_pos,
    }


def compute_metrics(
    y_true: np.ndarray,
    proba: np.ndarray,
    threshold: float,
    fn_cost: float,
    fp_cost: float,
) -> dict:
    y_true = np.asarray(y_true).astype(int)
    proba = np.asarray(proba, dtype=float)
    pred = predict_at_threshold(proba, threshold)
    cost = decision_cost(y_true, pred, fn_cost=fn_cost, fp_cost=fp_cost)
    at_100 = precision_recall_at_k(y_true, proba, 100)
    cm = confusion_matrix(y_true, pred, labels=[0, 1]).tolist()
    fpr_den = cost["fp"] + cost["tn"]
    fnr_den = cost["fn"] + cost["tp"]
    return {
        "pr_auc": _safe_ap(y_true, proba),
        "pr_auc_definition": "average_precision",
        "roc_auc": _safe_auc(y_true, proba),
        "threshold": float(threshold),
        "precision": float(precision_score(y_true, pred, zero_division=0)),
        "recall": float(recall_score(y_true, pred, zero_division=0)),
        "f1": float(f1_score(y_true, pred, zero_division=0)),
        "f2": float(fbeta_score(y_true, pred, beta=2, zero_division=0)),
        "balanced_accuracy": float(balanced_accuracy_score(y_true, pred)),
        "mcc": float(matthews_corrcoef(y_true, pred)) if len(np.unique(y_true)) > 1 else None,
        "fpr": float(cost["fp"] / fpr_den) if fpr_den else None,
        "fnr": float(cost["fn"] / fnr_den) if fnr_den else None,
        "confusion_matrix": {"labels": [0, 1], "matrix": cm},
        "precision_at_100": at_100["precision_at_k"],
        "recall_at_100": at_100["recall_at_k"],
        "at_100": at_100,
        "support_positive": int(np.sum(y_true == 1)),
        "support_negative": int(np.sum(y_true == 0)),
        "financial_cost": cost,
    }


def curve_payloads(y_true: np.ndarray, proba: np.ndarray, max_points: int = 120) -> dict:
    y_true = np.asarray(y_true).astype(int)
    proba = np.asarray(proba, dtype=float)
    precision, recall, _ = precision_recall_curve(y_true, proba)
    fpr, tpr, _ = roc_curve(y_true, proba)

    def _take(a, b):
        n = len(a)
        if n <= max_points:
            idx = np.arange(n)
        else:
            idx = np.linspace(0, n - 1, max_points).astype(int)
        return [float(x) for x in a[idx]], [float(x) for x in b[idx]]

    p, r = _take(precision, recall)
    f, t = _take(fpr, tpr)
    return {"pr": {"precision": p, "recall": r}, "roc": {"fpr": f, "tpr": t}}
