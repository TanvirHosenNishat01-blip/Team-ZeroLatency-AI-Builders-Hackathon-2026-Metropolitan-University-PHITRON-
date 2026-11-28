"""Two-tier drift sentinel.

Tier 1 watches unlabeled P(X) and score shift with PSI and two-sample KS.
Tier 2 scores mature labels only. Pending labels are excluded, not treated as legitimate.
Neither tier confirms concept drift by itself, and neither replaces a model.
"""

from __future__ import annotations

import numpy as np
from scipy.stats import ks_2samp

from fraudpulse.metrics import compute_metrics


def _unique_edges(reference: np.ndarray, bins: int = 10) -> np.ndarray | None:
    quantiles = np.linspace(0.0, 1.0, bins + 1)
    edges = np.quantile(np.asarray(reference, dtype=float), quantiles)
    edges = np.unique(edges)
    if edges.size < 2:
        return None
    # Include every observation. Quantile edges can leave the max in an open tail.
    edges = edges.astype(float)
    edges[0] = min(edges[0], float(np.min(reference))) - 1e-9
    edges[-1] = max(edges[-1], float(np.max(reference))) + 1e-9
    return edges


def _percents(values: np.ndarray, edges: np.ndarray) -> np.ndarray:
    counts, _ = np.histogram(np.asarray(values, dtype=float), bins=edges)
    total = counts.sum()
    if total == 0:
        return np.zeros(len(counts), dtype=float)
    return counts / total


def population_stability_index(reference: np.ndarray, current: np.ndarray, bins: int = 10, eps: float = 1e-6) -> dict:
    """PSI with quantile bins from the reference only.

    Empty bins are smoothed with `eps` and both distributions are renormalized.
    That is a continuity correction so a zero bin does not make PSI infinite.
    It is not evidence of stability.
    """
    reference = np.asarray(reference, dtype=float)
    current = np.asarray(current, dtype=float)
    reference = reference[np.isfinite(reference)]
    current = current[np.isfinite(current)]
    if reference.size < 20 or current.size < 20:
        return {"psi": None, "reason": "not_enough_finite_values", "bins": 0, "empty_reference_bins": None, "empty_current_bins": None}
    edges = _unique_edges(reference, bins=bins)
    if edges is None:
        return {"psi": None, "reason": "reference_has_no_spread", "bins": 0, "empty_reference_bins": None, "empty_current_bins": None}
    # Current values can fall outside the reference range. Expand the outer edges
    # for histogram inclusion, but the bin cut points still come from the reference.
    edges = edges.copy()
    edges[0] = min(edges[0], float(np.min(current)) - 1e-9)
    edges[-1] = max(edges[-1], float(np.max(current)) + 1e-9)
    expected = _percents(reference, edges)
    actual = _percents(current, edges)
    empty_reference = int(np.sum(expected == 0))
    empty_current = int(np.sum(actual == 0))
    expected_s = np.clip(expected, eps, None)
    actual_s = np.clip(actual, eps, None)
    expected_s = expected_s / expected_s.sum()
    actual_s = actual_s / actual_s.sum()
    psi = float(np.sum((actual_s - expected_s) * np.log(actual_s / expected_s)))
    return {
        "psi": psi,
        "bins": int(len(expected)),
        "empty_reference_bins": empty_reference,
        "empty_current_bins": empty_current,
        "reason": None,
        "smoothing_eps": eps,
    }


def psi_band(psi: float | None, moderate: float = 0.10, significant: float = 0.25) -> str:
    if psi is None:
        return "unknown"
    if psi > significant:
        return "significant"
    if psi >= moderate:
        return "moderate"
    return "stable"


def kolmogorov_smirnov(reference: np.ndarray, current: np.ndarray) -> dict:
    reference = np.asarray(reference, dtype=float)
    current = np.asarray(current, dtype=float)
    reference = reference[np.isfinite(reference)]
    current = current[np.isfinite(current)]
    if reference.size < 20 or current.size < 20:
        return {"statistic": None, "pvalue": None, "reason": "not_enough_finite_values"}
    result = ks_2samp(reference, current, alternative="two-sided", method="auto")
    return {"statistic": float(result.statistic), "pvalue": float(result.pvalue), "reason": None}


def benjamini_hochberg(pvalues: list[float | None], alpha: float = 0.01) -> list[dict]:
    """BH false-discovery control. None p-values are left unadjusted."""
    indexed = [(i, p) for i, p in enumerate(pvalues) if p is not None]
    adjusted = [None] * len(pvalues)
    rejected = [False] * len(pvalues)
    if not indexed:
        return [{"p_adjusted": None, "reject": False} for _ in pvalues]
    indexed.sort(key=lambda item: item[1])
    m = len(indexed)
    running = 1.0
    raw_adj = [1.0] * m
    for rank, (idx, pvalue) in enumerate(indexed, start=1):
        raw_adj[rank - 1] = pvalue * m / rank
    for i in range(m - 1, -1, -1):
        running = min(running, raw_adj[i])
        raw_adj[i] = running
    for (idx, _), adj in zip(indexed, raw_adj):
        adjusted[idx] = float(min(adj, 1.0))
        rejected[idx] = bool(adjusted[idx] <= alpha)
    return [{"p_adjusted": adjusted[i], "reject": rejected[i]} for i in range(len(pvalues))]


def tier1_report(
    reference: dict[str, np.ndarray],
    current: dict[str, np.ndarray],
    feature_names: list[str],
    moderate: float = 0.10,
    significant: float = 0.25,
    ks_alpha: float = 0.01,
    ks_min_statistic: float = 0.05,
) -> dict:
    features = []
    pvalues: list[float | None] = []
    for name in feature_names:
        psi = population_stability_index(reference[name], current[name])
        ks = kolmogorov_smirnov(reference[name], current[name])
        pvalues.append(ks["pvalue"])
        features.append({"feature": name, "psi": psi, "psi_band": psi_band(psi["psi"], moderate, significant), "ks": ks})
    adjustments = benjamini_hochberg(pvalues, alpha=ks_alpha)
    ks_flags = 0
    for row, adj in zip(features, adjustments):
        statistic = row["ks"]["statistic"]
        flagged = bool(adj["reject"] and statistic is not None and statistic >= ks_min_statistic)
        row["ks"]["p_adjusted"] = adj["p_adjusted"]
        row["ks"]["bh_reject"] = adj["reject"]
        row["ks"]["flagged"] = flagged
        row["ks"]["multiple_testing"] = "benjamini_hochberg"
        row["ks"]["min_statistic"] = ks_min_statistic
        ks_flags += int(flagged)
    score_psi = population_stability_index(reference["score"], current["score"])
    score_ks = kolmogorov_smirnov(reference["score"], current["score"])
    feature_psi_values = [row["psi"]["psi"] for row in features if row["psi"]["psi"] is not None]
    max_feature_psi = max(feature_psi_values) if feature_psi_values else None
    significant_features = [row["feature"] for row in features if row["psi_band"] == "significant"]
    moderate_features = [row["feature"] for row in features if row["psi_band"] == "moderate"]
    score_band = psi_band(score_psi["psi"], moderate, significant)
    if score_band == "significant" or significant_features or ks_flags >= 3:
        status = "significant"
    elif score_band == "moderate" or moderate_features or ks_flags >= 1:
        status = "moderate"
    elif score_band == "unknown" and max_feature_psi is None:
        status = "unknown"
    else:
        status = "stable"
    return {
        "status": status,
        "interpretation": "unlabeled_shift_suspected" if status in {"moderate", "significant"} else "no_unlabeled_shift_flag",
        "not_concept_drift": True,
        "psi_thresholds": {"stable_below": moderate, "significant_above": significant, "note": "Heuristics, not laws."},
        "score": {"psi": score_psi, "psi_band": score_band, "ks": score_ks},
        "features": features,
        "max_feature_psi": max_feature_psi,
        "ks_flagged_features": ks_flags,
        "significant_psi_features": significant_features,
        "moderate_psi_features": moderate_features,
    }


def tier2_report(
    y_true: np.ndarray,
    proba: np.ndarray,
    threshold: float,
    fn_cost: float,
    fp_cost: float,
    reference_pr_auc: float | None,
    reference_cost: float | None,
    pending_count: int,
    pr_auc_drop: float = 0.05,
    cost_increase_ratio: float = 1.25,
) -> dict:
    y_true = np.asarray(y_true).astype(int)
    proba = np.asarray(proba, dtype=float)
    metrics = None
    if y_true.size >= 20 and len(np.unique(y_true)) > 1:
        metrics = compute_metrics(y_true, proba, threshold, fn_cost, fp_cost)
    degradation = False
    reasons = []
    if metrics is None:
        reasons.append("not_enough_mature_labels_or_only_one_class")
    else:
        if reference_pr_auc is not None and metrics["pr_auc"] is not None:
            if reference_pr_auc - metrics["pr_auc"] >= pr_auc_drop:
                degradation = True
                reasons.append("mature_pr_auc_dropped")
        if reference_cost is not None and reference_cost > 0 and metrics["financial_cost"]["total_cost"] >= reference_cost * cost_increase_ratio:
            degradation = True
            reasons.append("mature_decision_cost_increased")
        if not reasons:
            reasons.append("no_degradation_rule_fired")
    return {
        "pending_labels_excluded": True,
        "pending_count": int(pending_count),
        "mature_count": int(y_true.size),
        "mature_positives": int(np.sum(y_true == 1)) if y_true.size else 0,
        "metrics": metrics,
        "degradation": degradation,
        "reasons": reasons,
        "rules": {"absolute_pr_auc_drop": pr_auc_drop, "cost_increase_ratio": cost_increase_ratio},
        "note": (
            "Pending labels are not counted as legitimate. "
            "A drop in aggregate mature-cohort metrics does not by itself prove that P(Y|X) changed."
        ),
    }


def combine_tiers(tier1: dict, tier2: dict | None) -> dict:
    unlabeled = tier1["status"] in {"moderate", "significant"}
    conditional = bool(tier2 and tier2.get("degradation"))
    if unlabeled and conditional:
        statement = (
            "Unlabeled shift and mature-cohort degradation are both present. "
            "That supports a human retrain review. It is still not automatic proof of concept drift, "
            "and the champion model is not replaced."
        )
        recommendation = "review_retrain"
    elif unlabeled:
        statement = (
            "Unlabeled covariate or score shift is suspected from PSI/KS. "
            "Conditional drift is not confirmed because mature labels do not show the degradation rule, "
            "or those labels are not available yet."
        )
        recommendation = "watch"
    elif conditional:
        statement = (
            "Mature-cohort metrics degraded without a tier-1 shift flag. "
            "Aggregate degradation alone does not prove P(Y|X) changed. Investigate mix, label delay, and sample size."
        )
        recommendation = "review_retrain"
    else:
        statement = "No tier-1 shift flag and no mature-cohort degradation rule."
        recommendation = "hold"
    return {
        "unlabeled_shift_suspected": unlabeled,
        "conditional_degradation_flag": conditional,
        "concept_drift_confirmed": False,
        "auto_replace": False,
        "recommendation": recommendation,
        "statement": statement,
    }
