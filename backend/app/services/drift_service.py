"""Tier-1 and tier-2 drift. Never promotes a model."""

from __future__ import annotations

import math

import numpy as np
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.runtime import get_model
from app.models.entities import DriftEvent, Prediction, Transaction, VerifiedLabel, utcnow
from app.services.settings_store import get_settings
from fraudpulse.drift import combine_tiers, tier1_report, tier2_report
from fraudpulse.paths import REFERENCE_NPZ
from fraudpulse.preprocess import transform, vector_from_parts

_REFERENCE: dict | None = None


def _reference() -> dict:
    global _REFERENCE
    if _REFERENCE is None:
        loaded = np.load(REFERENCE_NPZ, allow_pickle=False)
        _REFERENCE = {
            "x": np.asarray(loaded["x"], dtype=float),
            "score": np.asarray(loaded["score"], dtype=float),
            "feature_names": [str(name) for name in loaded["feature_names"]],
        }
    return _REFERENCE


def _sanitize(value):
    if isinstance(value, dict):
        return {str(key): _sanitize(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_sanitize(item) for item in value]
    if isinstance(value, (np.floating, float)):
        number = float(value)
        return number if math.isfinite(number) else None
    if isinstance(value, (np.integer, int)) and not isinstance(value, bool):
        return int(value)
    if isinstance(value, (np.bool_, bool)):
        return bool(value)
    return value


def _slim_tier1(report: dict) -> dict:
    features = []
    for row in report.get("features", []):
        features.append(
            {
                "feature": row["feature"],
                "psi": None if row["psi"]["psi"] is None else float(row["psi"]["psi"]),
                "psi_band": row["psi_band"],
                "empty_current_bins": row["psi"]["empty_current_bins"],
                "ks_statistic": row["ks"]["statistic"],
                "ks_pvalue": row["ks"]["pvalue"],
                "ks_p_adjusted": row["ks"]["p_adjusted"],
                "ks_flagged": row["ks"]["flagged"],
            }
        )
    score = report.get("score", {})
    return {
        "status": report.get("status"),
        "interpretation": report.get("interpretation"),
        "not_concept_drift": True,
        "psi_thresholds": report.get("psi_thresholds"),
        "max_feature_psi": report.get("max_feature_psi"),
        "ks_flagged_features": report.get("ks_flagged_features"),
        "significant_psi_features": report.get("significant_psi_features"),
        "moderate_psi_features": report.get("moderate_psi_features"),
        "score_psi": None if not score else score["psi"]["psi"],
        "score_psi_band": None if not score else score["psi_band"],
        "score_ks": None if not score else score["ks"]["statistic"],
        "score_ks_pvalue": None if not score else score["ks"]["pvalue"],
        "features": features,
        "reason": report.get("reason"),
    }


def compute_drift(db: Session, record: bool = True) -> dict:
    model = get_model()
    config = get_settings(db)
    if model is None:
        return {"status": "unknown", "statement": "No model is loaded.", "concept_drift_confirmed": False, "auto_replace": False}
    reference = _reference()
    rows = db.execute(
        select(Transaction, Prediction)
        .join(Prediction, Prediction.transaction_id == Transaction.id)
        .where(Transaction.source != "benchmark")
        .order_by(Transaction.created_at.desc())
        .limit(800)
    ).all()
    window = list(reversed(rows))
    if len(window) < 40:
        tier1 = {
            "status": "unknown",
            "interpretation": "not_enough_current_transactions",
            "not_concept_drift": True,
            "reason": "Fewer than 40 scored non-benchmark transactions are in the current window.",
            "features": [],
            "score": {"psi": {"psi": None}, "psi_band": "unknown", "ks": {"statistic": None, "pvalue": None}},
            "max_feature_psi": None,
            "ks_flagged_features": 0,
            "significant_psi_features": [],
            "moderate_psi_features": [],
            "psi_thresholds": {"stable_below": config["psi_moderate"], "significant_above": config["psi_significant"], "note": "Heuristics, not laws."},
        }
    else:
        raws = []
        scores = []
        for transaction, prediction in window:
            clock = float(transaction.dataset_time_seconds) if transaction.dataset_time_seconds is not None else float(transaction.event_time.timestamp())
            raws.append(vector_from_parts(float(transaction.amount), clock, np.asarray(transaction.components, dtype=float)))
            scores.append(float(prediction.score))
        current_x = transform(np.vstack(raws), model.preprocessor)
        ref_map = {name: reference["x"][:, index] for index, name in enumerate(reference["feature_names"])}
        cur_map = {name: current_x[:, index] for index, name in enumerate(reference["feature_names"])}
        ref_map["score"] = reference["score"]
        cur_map["score"] = np.asarray(scores, dtype=float)
        tier1 = tier1_report(
            ref_map,
            cur_map,
            reference["feature_names"],
            moderate=float(config["psi_moderate"]),
            significant=float(config["psi_significant"]),
            ks_alpha=float(config["ks_alpha"]),
            ks_min_statistic=float(config["ks_min_statistic"]),
        )
    now = utcnow()
    pending = int(
        db.scalar(select(func.count()).select_from(VerifiedLabel).where(VerifiedLabel.mature_at > now)) or 0
    )
    mature_rows = db.execute(
        select(VerifiedLabel.label, Prediction.score, VerifiedLabel.is_simulation)
        .join(Prediction, Prediction.transaction_id == VerifiedLabel.transaction_id)
        .where(VerifiedLabel.mature_at <= now)
    ).all()
    y = np.asarray([int(row[0]) for row in mature_rows], dtype=int)
    proba = np.asarray([float(row[1]) for row in mature_rows], dtype=float)
    sim_flags = [bool(row[2]) for row in mature_rows]
    if not mature_rows:
        source = "none"
    elif all(sim_flags):
        source = "simulation"
    elif not any(sim_flags):
        source = "production"
    else:
        source = "mixed"
    reference_metrics = model.meta.get("test_metrics") or {}
    reference_cost = None
    if reference_metrics.get("financial_cost"):
        reference_cost = float(reference_metrics["financial_cost"]["total_cost"])
    tier2 = tier2_report(
        y,
        proba,
        threshold=float(config["decision_threshold"]),
        fn_cost=float(config["fn_cost"]),
        fp_cost=float(config["fp_cost"]),
        reference_pr_auc=reference_metrics.get("pr_auc"),
        reference_cost=reference_cost,
        pending_count=pending,
        pr_auc_drop=float(config["tier2_pr_auc_drop"]),
        cost_increase_ratio=float(config["tier2_cost_increase_ratio"]),
    )
    tier2["cohort_source"] = source
    tier2["reference_basis"] = "champion benchmark test split, not the same rows as the mature cohort"
    combined = combine_tiers(_slim_compatible(tier1), tier2)
    payload = _sanitize(
        {
            "model_version": model.version,
            "window_rows": len(window),
            "tier1": _slim_tier1(tier1),
            "tier2": tier2,
            **combined,
        }
    )
    if record:
        last = db.scalar(select(DriftEvent).order_by(DriftEvent.created_at.desc()).limit(1))
        changed = last is None or last.status != payload["tier1"]["status"] or last.recommendation != payload["recommendation"]
        # Status changes are always stored. An unchanged sentinel is stored at most every 15 minutes
        # so a dashboard poll does not become the history.
        stale = last is None or (now - last.created_at).total_seconds() >= 900
        if changed or stale:
            db.add(
                DriftEvent(
                    model_version=model.version,
                    status=str(payload["tier1"]["status"]),
                    recommendation=str(payload["recommendation"]),
                    payload=payload,
                    created_at=now,
                )
            )
            db.commit()
    return payload


def _slim_compatible(tier1: dict) -> dict:
    """combine_tiers only reads status."""
    return tier1
