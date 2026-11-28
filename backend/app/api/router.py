"""HTTP API. Scoring responses are model outputs, not payment authorizations."""

from __future__ import annotations

import json
from datetime import timedelta

import numpy as np
from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.core.errors import APIError
from app.core.limiter import hit
from app.core.runtime import get_model
from app.core.security import create_token, current_user, hash_password, require, verify_password
from app.database.session import SessionLocal, get_db
from app.models.entities import (
    Alert,
    AuditLog,
    DriftEvent,
    InvestigationNote,
    ModelVersion,
    OverflowAlert,
    Prediction,
    Role,
    ShapExplanation,
    Transaction,
    User,
    VerifiedLabel,
    utcnow,
)
from app.schemas.api import (
    AlertPatch,
    CreateUserRequest,
    LabelRequest,
    LoginRequest,
    PromoteRequest,
    RetrainRequest,
    ScoreBatchRequest,
    ScoreRequest,
    ScoreResponse,
    SettingsPatch,
    SimulationStart,
)
from app.services.analytics import overview
from app.services.audit import audit
from app.services.benchmarks import list_benchmarks, run_benchmarks
from app.services.drift_service import compute_drift
from app.services.explanations import redis_available
from app.services.retrain import promote_model, retrain_candidate, rollback_model
from app.services.scoring import ScoreInput, score_many
from app.services.settings_store import get_settings, set_setting
from app.services.simulation import simulation_status, start_simulation, stop_simulation
from fraudpulse.cost import select_threshold
from fraudpulse.paths import ARTIFACTS

router = APIRouter()
ALL = ("payment_ops", "fraud_analyst", "ml_engineer")
INVESTIGATE = ("fraud_analyst", "ml_engineer")
GOVERN = ("ml_engineer",)


def _page(total: int, limit: int, offset: int, items: list) -> dict:
    return {"items": items, "total": total, "limit": limit, "offset": offset}


def _score_input(body: ScoreRequest, source: str = "api", simulation_run_id: str | None = None) -> ScoreInput:
    return ScoreInput(
        external_id=body.external_id,
        amount=body.amount,
        event_time=body.event_time,
        dataset_time_seconds=body.dataset_time_seconds,
        components=body.components,
        channel=body.channel,
        source=source,
        simulation_run_id=simulation_run_id,
    )


def _txn(transaction: Transaction) -> dict:
    prediction = transaction.prediction
    return {
        "transaction_id": transaction.id,
        "external_id": transaction.external_id,
        "amount": float(transaction.amount),
        "event_time": transaction.event_time,
        "fraud_score": None if prediction is None else prediction.score,
        "risk_level": None if prediction is None else prediction.risk_level,
        "recommendation": None if prediction is None else prediction.recommendation,
        "threshold": None if prediction is None else prediction.threshold,
        "model_version": None if prediction is None else prediction.model_version,
        "scoring_latency_ms": None if prediction is None else prediction.scoring_latency_ms,
        "source": transaction.source,
        "channel_metadata": transaction.channel,
        "created_at": transaction.created_at,
    }


@router.post("/auth/login")
def login(body: LoginRequest, request: Request, db: Session = Depends(get_db)):
    hit(f"login:{request.client.host if request.client else 'local'}", settings.login_rate_limit_per_minute)
    user = db.scalar(select(User).options(selectinload(User.role)).where(User.email == body.email))
    if user is None or not user.is_active or not verify_password(body.password, user.password_hash):
        raise APIError(401, "invalid_credentials", "Email or password is wrong.")
    return {
        "access_token": create_token(user),
        "token_type": "bearer",
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role.name,
        "demo_account": True,
    }


@router.get("/auth/me")
def me(user: User = Depends(current_user)):
    return {"id": user.id, "email": user.email, "full_name": user.full_name, "role": user.role.name, "demo_account": True}


@router.post("/transactions/score", response_model=ScoreResponse)
def score_one(body: ScoreRequest, db: Session = Depends(get_db), user: User = Depends(require(*ALL))):
    del user
    config = get_settings(db)
    rows, _wall = score_many(db, [_score_input(body)], config)
    item = rows[0]
    if not item["ok"]:
        error = item["error"]
        raise APIError(409, error["code"], error["message"], error)
    return item["result"]


@router.post("/transactions/score-batch")
def score_batch(body: ScoreBatchRequest, db: Session = Depends(get_db), user: User = Depends(require(*ALL))):
    del user
    config = get_settings(db)
    rows, wall = score_many(db, [_score_input(item) for item in body.transactions], config)
    return {"items": rows, "batch_latency_ms": wall, "count": len(rows)}


@router.get("/transactions")
def list_transactions(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    risk_level: str | None = None,
    recommendation: str | None = None,
    source: str | None = None,
    q: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(require(*ALL)),
):
    del user
    filters = []
    if source:
        filters.append(Transaction.source == source)
    else:
        filters.append(Transaction.source != "benchmark")
    if q:
        filters.append(or_(Transaction.external_id.ilike(f"%{q}%"), Transaction.id == q))
    if risk_level:
        filters.append(Prediction.risk_level == risk_level)
    if recommendation:
        filters.append(Prediction.recommendation == recommendation)
    base = select(Transaction).join(Prediction, Prediction.transaction_id == Transaction.id).where(*filters)
    total = int(db.scalar(select(func.count()).select_from(base.subquery())) or 0)
    rows = db.scalars(base.order_by(Transaction.created_at.desc()).offset(offset).limit(limit)).all()
    return _page(total, limit, offset, [_txn(row) for row in rows])


@router.get("/transactions/stream")
def stream_transactions(user: User = Depends(require(*ALL))):
    del user

    def generate():
        last = utcnow() - timedelta(seconds=2)
        ticks = 0
        while True:
            db = SessionLocal()
            try:
                rows = db.scalars(
                    select(Transaction)
                    .join(Prediction, Prediction.transaction_id == Transaction.id)
                    .where(Transaction.created_at > last, Transaction.source != "benchmark")
                    .order_by(Transaction.created_at.asc())
                    .limit(100)
                ).all()
                for row in rows:
                    last = row.created_at
                    yield "data: " + json.dumps(_txn(row), default=str) + "\n\n"
            finally:
                db.close()
            ticks += 1
            if ticks % 20 == 0:
                yield ": ping\n\n"
            import time

            time.sleep(0.5)

    return StreamingResponse(generate(), media_type="text/event-stream")


@router.get("/transactions/{transaction_id}")
def get_transaction(transaction_id: str, db: Session = Depends(get_db), user: User = Depends(require(*ALL))):
    del user
    row = db.scalar(select(Transaction).where(Transaction.id == transaction_id))
    if row is None:
        raise APIError(404, "not_found", "Transaction not found.")
    payload = _txn(row)
    payload["components"] = row.components
    payload["dataset_time_seconds"] = row.dataset_time_seconds
    payload["component_note"] = "V1–V28 are anonymized PCA components. Channel metadata is not a model feature."
    explanation = db.scalar(
        select(ShapExplanation).where(ShapExplanation.transaction_id == transaction_id).order_by(ShapExplanation.created_at.desc())
    )
    payload["explanation_status"] = None if explanation is None else explanation.status
    alert = db.scalar(select(Alert).where(Alert.transaction_id == transaction_id))
    payload["alert_id"] = None if alert is None else alert.id
    return payload


@router.get("/alerts")
def list_alerts(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    status: str | None = None,
    risk_level: str | None = None,
    q: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(require(*ALL)),
):
    del user
    filters = []
    if status:
        filters.append(Alert.status == status)
    if risk_level:
        filters.append(Alert.risk_level == risk_level)
    if q:
        filters.append(or_(Alert.id == q, Transaction.external_id.ilike(f"%{q}%"), Transaction.id == q))
    base = select(Alert).join(Transaction, Transaction.id == Alert.transaction_id).where(*filters)
    total = int(db.scalar(select(func.count()).select_from(base.subquery())) or 0)
    rows = db.scalars(base.order_by(Alert.score.desc(), Alert.created_at.asc()).offset(offset).limit(limit)).all()
    config = get_settings(db)
    from app.services.settings_store import operational_today

    day = operational_today(str(config["operational_timezone"]))
    from app.models.entities import DailyAlertCounter

    counter = db.get(DailyAlertCounter, day)
    overflow = int(db.scalar(select(func.count()).select_from(OverflowAlert).where(OverflowAlert.operational_date == day)) or 0)
    items = []
    for alert in rows:
        transaction = db.get(Transaction, alert.transaction_id)
        items.append(
            {
                "alert_id": alert.id,
                "transaction_id": alert.transaction_id,
                "external_id": None if transaction is None else transaction.external_id,
                "amount": None if transaction is None else float(transaction.amount),
                "event_time": None if transaction is None else transaction.event_time,
                "score": alert.score,
                "risk_level": alert.risk_level,
                "status": alert.status,
                "assignee_id": alert.assignee_id,
                "created_at": alert.created_at,
            }
        )
    page = _page(total, limit, offset, items)
    page["capacity"] = {
        "operational_date": str(day),
        "admitted": 0 if counter is None else counter.admitted_count,
        "cap": int(config["daily_alert_cap"]),
        "overflow": overflow,
        "policy": "Streaming admission cannot know the final top 100 of an unfinished day. Admitted investigations are not evicted.",
    }
    return page


@router.get("/alerts/{alert_id}")
def get_alert(alert_id: str, db: Session = Depends(get_db), user: User = Depends(require(*ALL))):
    del user
    alert = db.scalar(select(Alert).options(selectinload(Alert.notes)).where(Alert.id == alert_id))
    if alert is None:
        raise APIError(404, "not_found", "Alert not found.")
    transaction = db.get(Transaction, alert.transaction_id)
    explanation = db.scalar(select(ShapExplanation).where(ShapExplanation.transaction_id == alert.transaction_id))
    label = db.scalar(select(VerifiedLabel).where(VerifiedLabel.transaction_id == alert.transaction_id))
    return {
        "alert_id": alert.id,
        "transaction_id": alert.transaction_id,
        "transaction": None if transaction is None else _txn(transaction),
        "score": alert.score,
        "risk_level": alert.risk_level,
        "status": alert.status,
        "assignee_id": alert.assignee_id,
        "explanation_status": None if explanation is None else explanation.status,
        "verified_label": None
        if label is None
        else {
            "label": label.label,
            "source": label.source,
            "is_simulation": label.is_simulation,
            "mature_at": label.mature_at,
            "pending": label.mature_at > utcnow(),
            "note": "A verified label is not the analyst status. Pending labels are not legitimate.",
        },
        "notes": [
            {"id": note.id, "author_id": note.author_id, "body": note.body, "created_at": note.created_at}
            for note in sorted(alert.notes, key=lambda item: item.created_at)
        ],
        "created_at": alert.created_at,
        "updated_at": alert.updated_at,
    }


@router.patch("/alerts/{alert_id}")
def patch_alert(alert_id: str, body: AlertPatch, db: Session = Depends(get_db), user: User = Depends(require(*INVESTIGATE))):
    alert = db.scalar(select(Alert).where(Alert.id == alert_id))
    if alert is None:
        raise APIError(404, "not_found", "Alert not found.")
    if body.status is None and body.assignee_id is None and body.note is None:
        raise APIError(422, "empty_patch", "Provide a status, assignee, or note.")
    if body.assignee_id is not None and db.get(User, body.assignee_id) is None:
        raise APIError(422, "unknown_assignee", "Assignee does not exist.")
    if body.status is not None:
        alert.status = body.status
    if body.assignee_id is not None:
        alert.assignee_id = body.assignee_id
    if body.note:
        db.add(InvestigationNote(alert_id=alert.id, author_id=user.id, body=body.note))
    alert.updated_at = utcnow()
    audit(db, user.id, "update_alert", "alert", alert.id, body.model_dump(exclude_none=True))
    db.commit()
    return get_alert(alert.id, db, user)


@router.get("/explanations/{transaction_id}")
def get_explanation(transaction_id: str, db: Session = Depends(get_db), user: User = Depends(require(*ALL))):
    del user
    if db.get(Transaction, transaction_id) is None:
        raise APIError(404, "not_found", "Transaction not found.")
    explanation = db.scalar(
        select(ShapExplanation).where(ShapExplanation.transaction_id == transaction_id).order_by(ShapExplanation.created_at.desc())
    )
    if explanation is None:
        return {
            "transaction_id": transaction_id,
            "status": "not_queued",
            "reason": "TreeSHAP runs only for transactions admitted to the investigation queue. It is not on the scoring path.",
        }
    return {
        "transaction_id": transaction_id,
        "model_version": explanation.model_version,
        "status": explanation.status,
        "attempts": explanation.attempts,
        "output_space": explanation.output_space,
        "error": explanation.error,
        "payload": explanation.payload,
        "created_at": explanation.created_at,
        "finished_at": explanation.finished_at,
        "cache_key": {"transaction_id": transaction_id, "model_version": explanation.model_version},
    }


@router.post("/labels")
def add_label(body: LabelRequest, db: Session = Depends(get_db), user: User = Depends(require(*INVESTIGATE))):
    if db.get(Transaction, body.transaction_id) is None:
        raise APIError(404, "not_found", "Transaction not found.")
    mature_at = body.mature_at or utcnow()
    if mature_at.tzinfo is None:
        from datetime import timezone

        mature_at = mature_at.replace(tzinfo=timezone.utc)
    existing = db.scalar(select(VerifiedLabel).where(VerifiedLabel.transaction_id == body.transaction_id))
    if existing is None:
        existing = VerifiedLabel(
            transaction_id=body.transaction_id,
            label=body.label,
            source=body.source,
            is_simulation=body.is_simulation,
            mature_at=mature_at,
        )
        db.add(existing)
    else:
        existing.label = body.label
        existing.source = body.source
        existing.is_simulation = body.is_simulation
        existing.mature_at = mature_at
    audit(db, user.id, "upsert_label", "verified_label", body.transaction_id, {"label": body.label, "source": body.source, "is_simulation": body.is_simulation})
    db.commit()
    return {
        "transaction_id": body.transaction_id,
        "label": body.label,
        "mature_at": mature_at,
        "pending": mature_at > utcnow(),
        "is_simulation": body.is_simulation,
        "note": "This label does not change the analyst's investigation status. Pending labels are excluded from tier-2 metrics and are not treated as legitimate.",
    }


@router.get("/drift/status")
def drift_status(record: bool = True, db: Session = Depends(get_db), user: User = Depends(require(*ALL))):
    del user
    return compute_drift(db, record=record)


@router.get("/drift/history")
def drift_history(limit: int = Query(50, ge=1, le=200), db: Session = Depends(get_db), user: User = Depends(require(*ALL))):
    del user
    rows = db.scalars(select(DriftEvent).order_by(DriftEvent.created_at.desc()).limit(limit)).all()
    return {
        "items": [
            {
                "id": row.id,
                "model_version": row.model_version,
                "status": row.status,
                "recommendation": row.recommendation,
                "created_at": row.created_at,
                "payload": row.payload,
            }
            for row in rows
        ]
    }


@router.get("/models")
def list_models(db: Session = Depends(get_db), user: User = Depends(require(*ALL))):
    del user
    rows = db.scalars(select(ModelVersion).order_by(ModelVersion.created_at.desc())).all()
    return {
        "items": [
            {
                "id": row.id,
                "version": row.version,
                "status": row.status,
                "algorithm": row.algorithm,
                "threshold": row.threshold,
                "data_source": row.data_source,
                "parent_version": row.parent_version,
                "dataset_version": row.dataset_version,
                "created_at": row.created_at,
                "promoted_at": row.promoted_at,
                "promotion_report": row.promotion_report,
            }
            for row in rows
        ]
    }


@router.get("/models/metrics")
def model_metrics(user: User = Depends(require(*ALL))):
    del user
    model = get_model()
    if model is None:
        raise APIError(503, "model_unavailable", "No champion model is loaded.")
    meta = model.meta
    return {
        "model_version": model.version,
        "threshold": model.threshold,
        "selection_reason": meta.get("selection_reason"),
        "selection_rule": meta.get("selection_rule"),
        "training_class_weight": meta.get("training_class_weight"),
        "validation_metrics": meta.get("validation_metrics"),
        "test_metrics": meta.get("test_metrics"),
        "conventional_0_5_test_metrics": meta.get("conventional_0_5_test_metrics"),
        "comparison": [
            {
                "name": row["name"],
                "selected": row["selected"],
                "threshold": row["threshold"],
                "threshold_source": row["threshold_source"],
                "validation_pr_auc": row["validation"]["pr_auc"],
                "test_pr_auc": row["test"]["pr_auc"],
                "test_roc_auc": row["test"]["roc_auc"],
                "test_precision": row["test"]["precision"],
                "test_recall": row["test"]["recall"],
                "test_f1": row["test"]["f1"],
                "test_f2": row["test"]["f2"],
                "test_balanced_accuracy": row["test"]["balanced_accuracy"],
                "test_mcc": row["test"]["mcc"],
                "test_fpr": row["test"]["fpr"],
                "test_fnr": row["test"]["fnr"],
                "precision_at_100": row["test"]["precision_at_100"],
                "recall_at_100": row["test"]["recall_at_100"],
                "confusion_matrix": row["test"]["confusion_matrix"],
                "financial_cost": row["test"]["financial_cost"],
                "fit_seconds": row["fit_seconds"],
            }
            for row in meta.get("comparison", [])
        ],
        "curves_test": meta.get("curves_test"),
        "calibration_test": meta.get("calibration_test"),
        "threshold_sweep_validation": meta.get("threshold_sweep_validation"),
        "threshold_sweep_test_not_used_for_selection": meta.get("threshold_sweep_test_not_used_for_selection"),
        "gain_importance": meta.get("gain_importance"),
        "shap_summary": meta.get("shap_summary"),
        "dataset": meta.get("dataset"),
        "no_smote": meta.get("no_smote"),
        "lightgbm": meta.get("lightgbm"),
    }


def _resolve_model(db: Session, key: str) -> ModelVersion:
    row = db.get(ModelVersion, key)
    if row is None:
        row = db.scalar(select(ModelVersion).where(ModelVersion.version == key))
    if row is None:
        raise APIError(404, "not_found", "Model version not found.")
    return row


@router.post("/models/retrain")
def retrain(body: RetrainRequest, db: Session = Depends(get_db), user: User = Depends(require(*GOVERN))):
    return retrain_candidate(db, user, body)


@router.post("/models/{model_id}/promote")
def promote(model_id: str, body: PromoteRequest, db: Session = Depends(get_db), user: User = Depends(require(*GOVERN))):
    row = _resolve_model(db, model_id)
    return promote_model(db, user, row.id, body)


@router.post("/models/{model_id}/rollback")
def rollback(model_id: str, db: Session = Depends(get_db), user: User = Depends(require(*GOVERN))):
    row = _resolve_model(db, model_id)
    return rollback_model(db, user, row.id)


@router.get("/analytics/overview")
def analytics(db: Session = Depends(get_db), user: User = Depends(require(*ALL))):
    del user
    payload = overview(db)
    payload["redis"] = "ok" if redis_available() else "degraded"
    return payload


@router.get("/benchmarks/latency")
def get_benchmarks(db: Session = Depends(get_db), user: User = Depends(require(*ALL))):
    del user
    return {"items": list_benchmarks(db), "target_p95_ms": 50}


@router.post("/benchmarks/latency")
def post_benchmarks(db: Session = Depends(get_db), user: User = Depends(require(*GOVERN))):
    del user
    return run_benchmarks(db)


@router.post("/simulation/start")
def simulation_start(body: SimulationStart, db: Session = Depends(get_db), user: User = Depends(require("payment_ops", "ml_engineer"))):
    audit(db, user.id, "simulation_start", "simulation_run", None, body.model_dump())
    db.commit()
    return start_simulation(db, body)


@router.post("/simulation/stop")
def simulation_stop(db: Session = Depends(get_db), user: User = Depends(require("payment_ops", "ml_engineer"))):
    result = stop_simulation(db)
    audit(db, user.id, "simulation_stop", "simulation_run", result.get("run_id"), {"status": result.get("status")})
    db.commit()
    return result


@router.get("/simulation/status")
def simulation_get(db: Session = Depends(get_db), user: User = Depends(require(*ALL))):
    del user
    return simulation_status(db)


@router.get("/settings")
def read_settings(db: Session = Depends(get_db), user: User = Depends(require(*ALL))):
    del user
    return get_settings(db)


@router.patch("/settings")
def patch_settings(body: SettingsPatch, db: Session = Depends(get_db), user: User = Depends(require(*GOVERN))):
    changes = body.model_dump(exclude_none=True)
    if not changes:
        raise APIError(422, "empty_patch", "No settings were provided.")
    if "psi_moderate" in changes and "psi_significant" in changes and changes["psi_moderate"] >= changes["psi_significant"]:
        raise APIError(422, "invalid_psi", "psi_moderate must be below psi_significant.")
    for key, value in changes.items():
        set_setting(db, key, value, user.id)
    audit(db, user.id, "update_settings", "system_settings", None, changes)
    db.commit()
    warning = None
    if "fn_cost" in changes or "fp_cost" in changes:
        warning = "Cost weights were saved. The operating threshold still comes from the previous validation search until you retune it."
    return {"settings": get_settings(db), "warning": warning}


@router.post("/settings/retune-threshold")
def retune(db: Session = Depends(get_db), user: User = Depends(require(*GOVERN))):
    path = ARTIFACTS / "validation_scores.npz"
    if not path.exists():
        raise APIError(409, "validation_scores_missing", "Stored validation scores are not on disk, so the threshold cannot be searched again.")
    loaded = np.load(path)
    config = get_settings(db)
    chosen = select_threshold(loaded["y"], loaded["proba"], float(config["fn_cost"]), float(config["fp_cost"]))
    set_setting(db, "decision_threshold", chosen["threshold"], user.id)
    audit(
        db,
        user.id,
        "retune_threshold",
        "system_settings",
        "decision_threshold",
        {"threshold": chosen["threshold"], "validation_cost": chosen["cost"]["total_cost"], "source": "validation_scores_only"},
    )
    db.commit()
    return {
        "threshold": chosen["threshold"],
        "validation_cost": chosen["cost"],
        "conventional_0_5_validation": chosen["conventional_0_5"],
        "note": "Chosen from stored validation scores only. Test scores were not loaded.",
    }


@router.get("/audit")
def list_audit(limit: int = Query(100, ge=1, le=500), offset: int = Query(0, ge=0), db: Session = Depends(get_db), user: User = Depends(require(*GOVERN))):
    del user
    total = int(db.scalar(select(func.count()).select_from(AuditLog)) or 0)
    rows = db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).offset(offset).limit(limit)).all()
    return _page(
        total,
        limit,
        offset,
        [
            {
                "id": row.id,
                "user_id": row.user_id,
                "action": row.action,
                "entity_type": row.entity_type,
                "entity_id": row.entity_id,
                "request_id": row.request_id,
                "detail": row.detail,
                "created_at": row.created_at,
            }
            for row in rows
        ],
    )


@router.get("/users")
def list_users(db: Session = Depends(get_db), user: User = Depends(require(*GOVERN))):
    del user
    rows = db.scalars(select(User).options(selectinload(User.role)).order_by(User.email.asc())).all()
    return {
        "items": [
            {"id": row.id, "email": row.email, "full_name": row.full_name, "role": row.role.name, "is_active": row.is_active, "demo_account": row.email.endswith("@fraudpulse.local")}
            for row in rows
        ]
    }


@router.post("/users")
def create_user(body: CreateUserRequest, db: Session = Depends(get_db), user: User = Depends(require(*GOVERN))):
    if db.scalar(select(User).where(User.email == body.email)):
        raise APIError(409, "duplicate_user", "That email is already registered.")
    role = db.scalar(select(Role).where(Role.name == body.role))
    if role is None:
        raise APIError(422, "unknown_role", "Unknown role.")
    created = User(email=body.email, full_name=body.full_name, password_hash=hash_password(body.password), role_id=role.id, is_active=True)
    db.add(created)
    db.flush()
    audit(db, user.id, "create_user", "user", created.id, {"email": body.email, "role": body.role})
    db.commit()
    return {"id": created.id, "email": created.email, "role": body.role}


@router.get("/roles")
def list_roles(db: Session = Depends(get_db), user: User = Depends(require(*ALL))):
    del user
    rows = db.scalars(select(Role).order_by(Role.name.asc())).all()
    return {"items": [{"name": row.name, "description": row.description} for row in rows]}
