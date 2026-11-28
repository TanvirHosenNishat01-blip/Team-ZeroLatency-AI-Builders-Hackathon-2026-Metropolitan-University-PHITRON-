"""Authorization scoring. TreeSHAP is not imported or called on this path."""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal

import numpy as np
import xgboost as xgb
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.errors import APIError
from app.core.runtime import get_model
from app.models.entities import (
    Alert,
    DailyAlertCounter,
    OverflowAlert,
    Prediction,
    ShapExplanation,
    Transaction,
    new_id,
    utcnow,
)
from app.services.decisions import decide
from app.services.explanations import enqueue_many
from app.services.settings_store import operational_today
from fraudpulse.preprocess import transform, vector_from_parts


@dataclass
class ScoreInput:
    amount: float
    components: list[float]
    external_id: str | None = None
    event_time: datetime | None = None
    dataset_time_seconds: float | None = None
    channel: str | None = None
    source: str = "api"
    simulation_run_id: str | None = None


def _aware(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _lock_counter(db: Session, day, cap: int) -> DailyAlertCounter:
    db.execute(
        text(
            """
            INSERT INTO daily_alert_admission_counters
                (operational_date, admitted_count, cap, updated_at)
            VALUES (:day, 0, :cap, NOW())
            ON CONFLICT (operational_date) DO NOTHING
            """
        ),
        {"day": day, "cap": cap},
    )
    counter = db.scalar(select(DailyAlertCounter).where(DailyAlertCounter.operational_date == day).with_for_update())
    if counter is None:
        raise APIError(500, "counter_missing", "Daily admission counter could not be locked.")
    counter.cap = cap
    return counter


def score_many(db: Session, items: list[ScoreInput], config: dict) -> tuple[list[dict], float]:
    model = get_model()
    if model is None:
        raise APIError(503, "model_unavailable", "No champion model is loaded.")
    started = time.perf_counter()
    external_ids = [item.external_id for item in items if item.external_id]
    existing: dict[str, Transaction] = {}
    if external_ids:
        rows = db.scalars(select(Transaction).where(Transaction.external_id.in_(external_ids))).all()
        existing = {row.external_id: row for row in rows if row.external_id}
    seen: set[str] = set()
    prepared: list[tuple[int, ScoreInput]] = []
    results: list[dict | None] = [None] * len(items)
    for index, item in enumerate(items):
        if item.external_id and (item.external_id in seen or item.external_id in existing):
            prior = existing.get(item.external_id)
            results[index] = {
                "ok": False,
                "error": {
                    "code": "duplicate_transaction",
                    "message": "This external_id was already submitted.",
                    "transaction_id": prior.id if prior else None,
                },
            }
            continue
        if item.external_id:
            seen.add(item.external_id)
        prepared.append((index, item))
    if not prepared:
        db.rollback()
        return [row or {"ok": False, "error": {"code": "empty", "message": "No item."}} for row in results], (time.perf_counter() - started) * 1000

    raws = []
    clocks: list[float] = []
    events: list[datetime] = []
    for _, item in prepared:
        event_time = _aware(item.event_time or utcnow())
        clock = float(item.dataset_time_seconds) if item.dataset_time_seconds is not None else float(event_time.timestamp())
        raws.append(vector_from_parts(item.amount, clock, np.asarray(item.components, dtype=float)))
        clocks.append(clock)
        events.append(event_time)
    matrix = np.vstack(raws)
    pre_started = time.perf_counter()
    scaled = transform(matrix, model.preprocessor)
    pre_done = time.perf_counter()
    scores = np.asarray(
        model.booster.predict(xgb.DMatrix(scaled, feature_names=model.feature_names)),
        dtype=float,
    ).reshape(-1)
    inferred = time.perf_counter()
    decisions = [decide(float(score), config) for score in scores]
    decided = time.perf_counter()
    share = max(len(prepared), 1)
    preprocess_ms = (pre_done - pre_started) * 1000 / share
    inference_ms = (inferred - pre_done) * 1000 / share
    decision_ms = (decided - inferred) * 1000 / share
    admit_any = any(decision["admit"] and prepared[offset][1].source != "benchmark" for offset, decision in enumerate(decisions))
    counter = _lock_counter(db, operational_today(str(config["operational_timezone"])), int(config["daily_alert_cap"])) if admit_any else None
    explanation_ids: list[str] = []
    now = utcnow()
    service_ms = (time.perf_counter() - started) * 1000
    # Parents are inserted in one statement. Children follow in a second.
    # The commit stays synchronous, so a failed insert still rolls the batch back.
    for offset, (index, item) in enumerate(prepared):
        decision = decisions[offset]
        transaction = Transaction(
            id=new_id(),
            external_id=item.external_id,
            amount=Decimal(str(round(float(item.amount), 2))),
            event_time=events[offset],
            dataset_time_seconds=item.dataset_time_seconds,
            components=[float(value) for value in item.components],
            channel=item.channel,
            source=item.source,
            simulation_run_id=item.simulation_run_id,
            created_at=now,
        )
        db.add(transaction)
        prepared[offset] = (index, item, transaction, decision)  # type: ignore[call-arg]
    db.flush()
    for offset, packed in enumerate(prepared):
        index, item, transaction, decision = packed
        db.add(
            Prediction(
                id=new_id(),
                transaction_id=transaction.id,
                model_version=model.version,
                score=float(scores[offset]),
                threshold=float(decision["threshold"]),
                risk_level=decision["risk_level"],
                recommendation=decision["recommendation"],
                preprocess_ms=preprocess_ms,
                inference_ms=inference_ms,
                decision_ms=decision_ms,
                scoring_latency_ms=service_ms,
                created_at=now,
            )
        )
        admitted = False
        overflow = False
        queue_eligible = decision["admit"] and item.source != "benchmark"
        if queue_eligible:
            assert counter is not None
            if counter.admitted_count >= int(config["daily_alert_cap"]):
                db.add(
                    OverflowAlert(
                        id=new_id(),
                        transaction_id=transaction.id,
                        score=float(scores[offset]),
                        risk_level=decision["risk_level"],
                        reason="daily_cap",
                        operational_date=counter.operational_date,
                        created_at=now,
                    )
                )
                overflow = True
            else:
                counter.admitted_count += 1
                counter.updated_at = now
                db.add(
                    Alert(
                        id=new_id(),
                        transaction_id=transaction.id,
                        model_version=model.version,
                        score=float(scores[offset]),
                        risk_level=decision["risk_level"],
                        status="New",
                        created_at=now,
                        updated_at=now,
                    )
                )
                explanation = ShapExplanation(
                    id=new_id(),
                    transaction_id=transaction.id,
                    model_version=model.version,
                    status="queued",
                    attempts=0,
                    created_at=now,
                )
                db.add(explanation)
                explanation_ids.append(explanation.id)
                admitted = True
        results[index] = {
            "ok": True,
            "result": {
                "transaction_id": transaction.id,
                "external_id": transaction.external_id,
                "fraud_score": float(scores[offset]),
                "risk_level": decision["risk_level"],
                "recommendation": decision["recommendation"],
                "threshold": float(decision["threshold"]),
                "model_version": model.version,
                "scoring_latency_ms": service_ms,
                "admitted_to_queue": admitted,
                "overflow": overflow,
                "timestamp": now,
                "source": item.source,
            },
        }
    db.commit()
    wall_ms = (time.perf_counter() - started) * 1000
    for row in results:
        if row and row.get("ok"):
            row["result"]["scoring_latency_ms"] = wall_ms
    if explanation_ids:
        enqueue_many(explanation_ids)
    return [row or {"ok": False, "error": {"code": "empty", "message": "No item."}} for row in results], wall_ms
