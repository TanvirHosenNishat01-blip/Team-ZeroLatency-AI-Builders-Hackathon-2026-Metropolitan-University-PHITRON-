"""Human-gated candidate training. Nothing in this module promotes a model."""

from __future__ import annotations

import json
from datetime import datetime, timezone

import numpy as np
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import APIError
from app.core.runtime import get_model
from app.models.entities import ModelVersion, Prediction, Transaction, VerifiedLabel, utcnow
from app.services.audit import audit
from app.services.settings_store import get_settings
from fraudpulse.cost import select_threshold
from fraudpulse.data_pipeline import prepare_dataset
from fraudpulse.metrics import compute_metrics
from fraudpulse.paths import DATASET_CSV, ROOT
from fraudpulse.preprocess import fit_preprocessor, frame_to_matrix, save_preprocessor, transform
from fraudpulse.train import _fit_xgb
import xgboost as xgb


def _scores(booster: xgb.Booster, matrix: np.ndarray, names: list[str]) -> np.ndarray:
    return np.asarray(booster.predict(xgb.DMatrix(matrix, feature_names=names)), dtype=float).reshape(-1)


def _save_candidate(booster, preprocessor, meta, version: str) -> dict[str, str]:
    folder = ROOT / "artifacts" / "models" / version
    folder.mkdir(parents=True, exist_ok=True)
    model_path = folder / "model.ubj"
    pre_path = folder / "preprocessor.json"
    meta_path = folder / "model_meta.json"
    booster.feature_names = list(preprocessor["feature_names"])
    booster.save_model(str(model_path))
    save_preprocessor(preprocessor, pre_path)
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return {
        "artifact_path": str(model_path.relative_to(ROOT)),
        "preprocessor_path": str(pre_path.relative_to(ROOT)),
        "meta_path": str(meta_path.relative_to(ROOT)),
    }


def _fit_pair(x_train, y_train, x_val, y_val, fn_cost, fp_cost, max_rounds: int):
    booster, info = _fit_xgb(
        x_train,
        y_train,
        x_val,
        y_val,
        scale_pos_weight=1.0,
        n_estimators=max_rounds,
        early_stopping_rounds=min(20, max(5, max_rounds // 5)),
    )
    proba_val = _scores(booster, x_val, list(booster.feature_names))
    chosen = select_threshold(y_val, proba_val, fn_cost, fp_cost)
    val_metrics = compute_metrics(y_val, proba_val, chosen["threshold"], fn_cost, fp_cost)
    return booster, info, chosen, val_metrics


def retrain_candidate(db: Session, user, body) -> dict:
    config = get_settings(db)
    champion = get_model()
    if champion is None:
        raise APIError(503, "model_unavailable", "No champion model is loaded.")
    fn_cost = float(config["fn_cost"])
    fp_cost = float(config["fp_cost"])
    if body.use_benchmark_training_set:
        if not DATASET_CSV.exists():
            raise APIError(409, "dataset_missing", "The benchmark CSV is not on disk. See datasets/README.md.")
        prepared = prepare_dataset(DATASET_CSV)
        raw_train = frame_to_matrix(prepared["parts"]["train"])
        raw_val = frame_to_matrix(prepared["parts"]["val"])
        y_train = prepared["parts"]["train"]["Class"].to_numpy(dtype=int)
        y_val = prepared["parts"]["val"]["Class"].to_numpy(dtype=int)
        preprocessor = fit_preprocessor(raw_train)
        x_train = transform(raw_train, preprocessor)
        x_val = transform(raw_val, preprocessor)
        data_source = "benchmark"
        population_note = (
            "Candidate was fit on the original chronological training split and the threshold "
            "was chosen on the original validation split. The untouched test split was not used."
        )
    else:
        now = utcnow()
        rows = db.execute(
            select(VerifiedLabel, Transaction)
            .join(Transaction, Transaction.id == VerifiedLabel.transaction_id)
            .where(VerifiedLabel.mature_at <= now)
            .order_by(Transaction.event_time.asc())
        ).all()
        pending = db.scalar(select(func.count()).select_from(VerifiedLabel).where(VerifiedLabel.mature_at > now))
        if len(rows) < 20:
            raise APIError(
                409,
                "insufficient_mature_labels",
                "Not enough mature labels for a candidate. Pending labels are not treated as legitimate and are not used as negatives.",
                {"mature": len(rows), "pending": int(pending or 0), "required_mature": 20},
            )
        y_all = np.asarray([int(label.label) for label, _ in rows], dtype=int)
        if int((y_all == 1).sum()) < 5 or int((y_all == 0).sum()) < 5:
            raise APIError(409, "insufficient_class_support", "Mature labels need at least 5 fraud and 5 legitimate rows.", {"mature": len(rows)})
        cut = max(int(len(rows) * 0.75), len(rows) - max(int(len(rows) * 0.25), 1))
        cut = min(max(cut, 1), len(rows) - 1)
        train_rows, val_rows = rows[:cut], rows[cut:]
        y_train = np.asarray([int(label.label) for label, _ in train_rows], dtype=int)
        y_val = np.asarray([int(label.label) for label, _ in val_rows], dtype=int)
        if len(np.unique(y_train)) < 2 or len(np.unique(y_val)) < 2:
            raise APIError(409, "split_missing_class", "The chronological mature-label split does not contain both classes in train and validation.")

        def matrix(group):
            raws = []
            for _, transaction in group:
                clock = float(transaction.dataset_time_seconds) if transaction.dataset_time_seconds is not None else float(transaction.event_time.timestamp())
                raws.append(vector_from_parts_local(float(transaction.amount), clock, np.asarray(transaction.components, dtype=float)))
            return np.vstack(raws)

        raw_train = matrix(train_rows)
        raw_val = matrix(val_rows)
        preprocessor = fit_preprocessor(raw_train)
        x_train = transform(raw_train, preprocessor)
        x_val = transform(raw_val, preprocessor)
        data_source = "mature_labels"
        population_note = (
            "Candidate was fit only on mature operational labels, split chronologically. "
            "Pending labels were excluded. This holdout is not the benchmark test split, so it does not "
            "by itself prove that P(Y|X) changed."
        )
    booster, info, chosen, val_metrics = _fit_pair(x_train, y_train, x_val, y_val, fn_cost, fp_cost, body.max_rounds)
    version = "xgb-candidate-" + datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    champion_val = (champion.meta.get("validation_metrics") or {}).get("pr_auc")
    comparable = data_source == "benchmark"
    beats = None
    if comparable and champion_val is not None and val_metrics["pr_auc"] is not None:
        beats = bool(val_metrics["pr_auc"] >= float(champion_val) - 1e-6)
    meta = {
        "model_version": version,
        "algorithm": "xgboost",
        "selected_variant": "xgboost_standard",
        "threshold": chosen["threshold"],
        "threshold_source": "candidate_validation_cost_minimization",
        "fn_cost": fn_cost,
        "fp_cost": fp_cost,
        "parent_version": champion.version,
        "data_source": data_source,
        "validation_metrics": val_metrics,
        "fit": info,
        "population_note": population_note,
        "training_policy": "scale_pos_weight=1 and a validation cost threshold. Extreme class weighting lost on the benchmark and is not repeated here.",
        "test_metrics_not_computed": True,
    }
    paths = _save_candidate(booster, preprocessor, _jsonable(meta), version)
    row = ModelVersion(
        version=version,
        status="candidate",
        algorithm="xgboost",
        artifact_path=paths["artifact_path"],
        preprocessor_path=paths["preprocessor_path"],
        meta_path=paths["meta_path"],
        dataset_version=champion.meta.get("dataset", {}).get("sha256", "operational")[:16],
        training_config=info,
        metrics=_jsonable({"validation": val_metrics, "threshold": chosen["threshold"], "comparable_to_champion_validation": comparable, "beats_champion_validation_pr_auc": beats}),
        threshold=float(chosen["threshold"]),
        parent_version=champion.version,
        data_source=data_source,
        promotion_report=_jsonable(
            {
                "population_note": population_note,
                "comparable_to_champion_validation": comparable,
                "beats_champion_validation_pr_auc": beats,
                "champion_validation_pr_auc": champion_val,
                "candidate_validation_pr_auc": val_metrics["pr_auc"],
                "candidate_validation_cost": val_metrics["financial_cost"]["total_cost"],
                "auto_replace": False,
            }
        ),
        created_by=user.id,
    )
    db.add(row)
    audit(db, user.id, "retrain_candidate", "model_version", version, {"data_source": data_source, "reason": body.reason})
    db.commit()
    db.refresh(row)
    return {
        "id": row.id,
        "version": version,
        "status": "candidate",
        "data_source": data_source,
        "threshold": float(chosen["threshold"]),
        "validation": val_metrics,
        "promotion_report": row.promotion_report,
        "auto_replace": False,
    }


def vector_from_parts_local(amount, clock, components):
    from fraudpulse.preprocess import vector_from_parts

    return vector_from_parts(amount, clock, components)


def _jsonable(value):
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_jsonable(v) for v in value]
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, float):
        return value
    return value


def promote_model(db: Session, user, version_id: str, body) -> dict:
    row = db.get(ModelVersion, version_id)
    if row is None:
        raise APIError(404, "not_found", "Model version not found.")
    if row.status == "champion":
        raise APIError(409, "already_champion", "That version is already the champion.")
    if row.status not in {"candidate", "archived"}:
        raise APIError(409, "not_promotable", "Only a candidate or an archived version can be promoted.")
    report = row.promotion_report or {}
    if row.data_source != "benchmark" and not body.acknowledge_different_population:
        raise APIError(409, "acknowledge_population", "This candidate was not evaluated on the benchmark validation split. Pass acknowledge_different_population to promote it anyway.")
    beats = report.get("beats_champion_validation_pr_auc")
    if beats is False and not body.acknowledge_weaker_candidate:
        raise APIError(409, "acknowledge_weaker", "Candidate validation PR-AUC does not beat the champion. Pass acknowledge_weaker_candidate to promote it anyway.")
    current = db.scalar(select(ModelVersion).where(ModelVersion.status == "champion"))
    if current is not None and current.id != row.id:
        current.status = "archived"
    row.status = "champion"
    row.promoted_at = utcnow()
    _point_current(row)
    from fraudpulse.model import load_scoring_model

    model = load_scoring_model(ROOT / row.artifact_path, ROOT / row.preprocessor_path, ROOT / row.meta_path)
    from app.core.runtime import set_model
    from app.services.settings_store import set_setting

    set_model(model)
    set_setting(db, "decision_threshold", float(row.threshold), user.id)
    audit(db, user.id, "promote_model", "model_version", row.version, {"note": body.note, "previous": current.version if current else None})
    db.commit()
    return {"version": row.version, "status": "champion", "threshold": row.threshold}


def rollback_model(db: Session, user, version_id: str) -> dict:
    target = db.get(ModelVersion, version_id)
    if target is None:
        raise APIError(404, "not_found", "Model version not found.")
    if target.status != "archived":
        raise APIError(409, "not_archived", "Rollback target must be an archived champion.")
    current = db.scalar(select(ModelVersion).where(ModelVersion.status == "champion"))
    if current is not None:
        current.status = "archived"
    target.status = "champion"
    target.promoted_at = utcnow()
    _point_current(target)
    from fraudpulse.model import load_scoring_model
    from app.core.runtime import set_model
    from app.services.settings_store import set_setting

    model = load_scoring_model(ROOT / target.artifact_path, ROOT / target.preprocessor_path, ROOT / target.meta_path)
    set_model(model)
    set_setting(db, "decision_threshold", float(target.threshold), user.id)
    audit(db, user.id, "rollback_model", "model_version", target.version, {"replaced": current.version if current else None})
    db.commit()
    return {"version": target.version, "status": "champion", "threshold": target.threshold}


def _point_current(row: ModelVersion) -> None:
    payload = {
        "model_version": row.version,
        "model_path": row.artifact_path,
        "preprocessor_path": row.preprocessor_path,
        "meta_path": row.meta_path,
        "status": "champion",
    }
    (ROOT / "artifacts" / "current.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
