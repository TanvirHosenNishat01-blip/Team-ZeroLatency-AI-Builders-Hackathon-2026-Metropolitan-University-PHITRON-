"""Overview figures from stored rows. Estimates are labeled in the payload."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.runtime import get_model
from app.models.entities import Alert, DailyAlertCounter, DriftEvent, OverflowAlert, Prediction, ShapExplanation, Transaction, VerifiedLabel, utcnow
from app.services.settings_store import get_settings, operational_today


def overview(db: Session) -> dict:
    config = get_settings(db)
    day = operational_today(str(config["operational_timezone"]))
    business = Transaction.source != "benchmark"
    processed = int(db.scalar(select(func.count()).select_from(Transaction).where(business)) or 0)
    by_source = dict(
        db.execute(select(Transaction.source, func.count()).where(business).group_by(Transaction.source)).all()
    )
    flagged = int(
        db.scalar(
            select(func.count())
            .select_from(Prediction)
            .join(Transaction, Transaction.id == Prediction.transaction_id)
            .where(business, Prediction.risk_level.in_(("high", "critical")))
        )
        or 0
    )
    pending = int(
        db.scalar(select(func.count()).select_from(Alert).where(Alert.status.in_(("New", "Under Investigation", "Escalated")))) or 0
    )
    analyst_confirmed = int(db.scalar(select(func.count()).select_from(Alert).where(Alert.status == "Confirmed Fraud")) or 0)
    analyst_legitimate = int(db.scalar(select(func.count()).select_from(Alert).where(Alert.status == "Legitimate Transaction")) or 0)
    now = utcnow()
    mature = db.execute(
        select(VerifiedLabel.label, VerifiedLabel.is_simulation, Transaction.amount, Prediction.score, Prediction.threshold)
        .join(Transaction, Transaction.id == VerifiedLabel.transaction_id)
        .join(Prediction, Prediction.transaction_id == VerifiedLabel.transaction_id)
        .where(VerifiedLabel.mature_at <= now)
    ).all()
    pending_labels = int(db.scalar(select(func.count()).select_from(VerifiedLabel).where(VerifiedLabel.mature_at > now)) or 0)
    observed_loss = 0.0
    estimated_avoided = 0.0
    mature_fraud = 0
    for label, _sim, amount, score, threshold in mature:
        if int(label) != 1:
            continue
        mature_fraud += 1
        if float(score) >= float(threshold):
            estimated_avoided += float(amount)
        else:
            observed_loss += float(amount)
    counter = db.get(DailyAlertCounter, day)
    admitted = int(counter.admitted_count) if counter else 0
    cap = int(config["daily_alert_cap"])
    overflow = int(db.scalar(select(func.count()).select_from(OverflowAlert).where(OverflowAlert.operational_date == day)) or 0)
    latency_values = db.scalars(
        select(Prediction.scoring_latency_ms)
        .join(Transaction, Transaction.id == Prediction.transaction_id)
        .where(business)
        .order_by(Prediction.created_at.desc())
        .limit(500)
    ).all()
    p95 = None
    if latency_values:
        ordered = sorted(float(value) for value in latency_values)
        p95 = ordered[min(len(ordered) - 1, int(round(0.95 * (len(ordered) - 1))))]
    latest_drift = db.scalar(select(DriftEvent).order_by(DriftEvent.created_at.desc()).limit(1))
    model = get_model()
    queued = int(db.scalar(select(func.count()).select_from(ShapExplanation).where(ShapExplanation.status == "queued")) or 0)
    running = int(db.scalar(select(func.count()).select_from(ShapExplanation).where(ShapExplanation.status == "running")) or 0)
    minutes = float(config["minutes_per_case"])
    return {
        "processed_transactions": processed,
        "by_source": {str(key): int(value) for key, value in by_source.items()},
        "flagged_high_or_critical": flagged,
        "analyst_confirmed_fraud": analyst_confirmed,
        "analyst_legitimate": analyst_legitimate,
        "pending_investigations": pending,
        "mature_fraud_labels": mature_fraud,
        "pending_labels": pending_labels,
        "pending_labels_are_not_legitimate": True,
        "observed_missed_fraud_amount": None if not mature else round(observed_loss, 2),
        "estimated_avoided_loss_amount": None if not mature else round(estimated_avoided, 2),
        "loss_note": "Observed missed amount sums mature fraud labels scored below the threshold. Estimated avoided loss sums mature fraud labels scored at or above it. It is not recovered cash.",
        "model": {"loaded": model is not None, "version": None if model is None else model.version},
        "drift": None
        if latest_drift is None
        else {"status": latest_drift.status, "recommendation": latest_drift.recommendation, "created_at": latest_drift.created_at},
        "p95_scoring_latency_ms": p95,
        "p95_note": "Percentile of stored service latencies for the latest non-benchmark scores. It is not the HTTP benchmark.",
        "queue": {
            "operational_date": str(day),
            "timezone": config["operational_timezone"],
            "admitted": admitted,
            "cap": cap,
            "utilization": admitted / cap if cap else None,
            "overflow_today": overflow,
            "policy": "First high-risk admissions fill the cap. Active investigations are not evicted. A stream cannot know the final top 100 of an unfinished day.",
        },
        "worker": {"queued": queued, "running": running},
        "estimated_investigation_hours": round(admitted * minutes / 60.0, 2),
        "investigation_hours_note": f"Estimate using {minutes:g} minutes per admitted case. Not a timesheet.",
        "decision_cost_weights": {"fn_cost": config["fn_cost"], "fp_cost": config["fp_cost"]},
    }
