"""Operational decision cost. Distinct from training class weights.

Total cost = (fn_cost * FN) + (fp_cost * FP), counted in decisions, not currency.
The default ratio is 10:1. Thresholds are chosen only from validation scores.
"""

from __future__ import annotations

import numpy as np

from fraudpulse.constants import DEFAULT_FN_COST, DEFAULT_FP_COST


def confusion_counts(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, int]:
    y_true = np.asarray(y_true).astype(int)
    y_pred = np.asarray(y_pred).astype(int)
    tp = int(np.sum((y_true == 1) & (y_pred == 1)))
    fp = int(np.sum((y_true == 0) & (y_pred == 1)))
    tn = int(np.sum((y_true == 0) & (y_pred == 0)))
    fn = int(np.sum((y_true == 1) & (y_pred == 0)))
    return {"tp": tp, "fp": fp, "tn": tn, "fn": fn}


def decision_cost(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    fn_cost: float = DEFAULT_FN_COST,
    fp_cost: float = DEFAULT_FP_COST,
) -> dict[str, float | int]:
    counts = confusion_counts(y_true, y_pred)
    total = float(fn_cost) * counts["fn"] + float(fp_cost) * counts["fp"]
    return {
        **counts,
        "fn_cost": float(fn_cost),
        "fp_cost": float(fp_cost),
        "total_cost": float(total),
    }


def predict_at_threshold(proba: np.ndarray, threshold: float) -> np.ndarray:
    return (np.asarray(proba) >= float(threshold)).astype(int)


def threshold_grid(proba: np.ndarray) -> np.ndarray:
    proba = np.asarray(proba, dtype=float)
    quantiles = np.quantile(proba, np.linspace(0.0, 1.0, 401))
    linear = np.linspace(0.01, 0.99, 99)
    grid = np.unique(np.concatenate([quantiles, linear, np.array([0.5])]))
    return grid[(grid > 0.0) & (grid < 1.0)]


def select_threshold(
    y_true: np.ndarray,
    proba: np.ndarray,
    fn_cost: float = DEFAULT_FN_COST,
    fp_cost: float = DEFAULT_FP_COST,
) -> dict:
    """Minimize decision cost on the provided set. Callers must pass validation only."""
    y_true = np.asarray(y_true).astype(int)
    proba = np.asarray(proba, dtype=float)
    best: dict | None = None
    sweep = []
    for threshold in threshold_grid(proba):
        pred = predict_at_threshold(proba, threshold)
        stats = decision_cost(y_true, pred, fn_cost=fn_cost, fp_cost=fp_cost)
        point = {"threshold": float(threshold), **stats}
        sweep.append(point)
        if best is None or point["total_cost"] < best["total_cost"] or (
            point["total_cost"] == best["total_cost"] and point["threshold"] > best["threshold"]
        ):
            # Tie-break toward the higher threshold (fewer positives) when cost is equal.
            best = point
    assert best is not None
    conventional = decision_cost(y_true, predict_at_threshold(proba, 0.5), fn_cost=fn_cost, fp_cost=fp_cost)
    return {
        "threshold": best["threshold"],
        "cost": best,
        "conventional_0_5": {"threshold": 0.5, **conventional},
        "sweep_size": len(sweep),
        "fn_cost": float(fn_cost),
        "fp_cost": float(fp_cost),
    }


def downsample_sweep(sweep_source_y: np.ndarray, proba: np.ndarray, fn_cost: float, fp_cost: float, points: int = 80) -> list[dict]:
    """A short curve for charts. Not used to choose the threshold."""
    grid = np.linspace(0.01, 0.99, points)
    rows = []
    for threshold in grid:
        stats = decision_cost(sweep_source_y, predict_at_threshold(proba, float(threshold)), fn_cost, fp_cost)
        rows.append({"threshold": float(threshold), "total_cost": stats["total_cost"], "fp": stats["fp"], "fn": stats["fn"]})
    return rows
