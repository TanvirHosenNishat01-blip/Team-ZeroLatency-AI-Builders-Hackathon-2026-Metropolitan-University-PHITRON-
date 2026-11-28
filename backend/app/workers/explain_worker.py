"""Background TreeSHAP. The scoring request never calls this function itself."""

from __future__ import annotations

import logging
import math
import threading
import time

import numpy as np
from sqlalchemy import select, text

from app.core.runtime import get_model, set_model
from app.database.session import SessionLocal
from app.models.entities import ShapExplanation, Transaction, utcnow
from app.services.explanations import QUEUE_NAME, redis_available
from fraudpulse.explain import explain_row
from fraudpulse.model import load_scoring_model
from fraudpulse.paths import SHAP_BACKGROUND_NPZ
from fraudpulse.preprocess import transform, vector_from_parts

logger = logging.getLogger("fraudpulse.worker")
_BACKGROUND: np.ndarray | None = None


def _background() -> np.ndarray:
    global _BACKGROUND
    if _BACKGROUND is None:
        _BACKGROUND = np.asarray(np.load(SHAP_BACKGROUND_NPZ)["x"], dtype=float)
    return _BACKGROUND


def _sanitize(value):
    if isinstance(value, dict):
        return {str(key): _sanitize(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_sanitize(item) for item in value]
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, (np.floating,)):
        number = float(value)
        return number if math.isfinite(number) else None
    if isinstance(value, (np.integer,)):
        return int(value)
    return value


def process_explanation(explanation_id: str) -> str:
    db = SessionLocal()
    try:
        claimed = db.execute(
            text(
                """
                UPDATE shap_explanations
                SET status = 'running', attempts = attempts + 1, started_at = NOW()
                WHERE id = :id AND status = 'queued'
                RETURNING id
                """
            ),
            {"id": explanation_id},
        ).first()
        db.commit()
        if claimed is None:
            return "not_queued"
        explanation = db.get(ShapExplanation, explanation_id)
        transaction = db.get(Transaction, explanation.transaction_id)
        model = get_model()
        if model is None:
            model = load_scoring_model()
            set_model(model)
        clock = float(transaction.dataset_time_seconds) if transaction.dataset_time_seconds is not None else float(transaction.event_time.timestamp())
        raw = vector_from_parts(float(transaction.amount), clock, np.asarray(transaction.components, dtype=float))
        scaled = transform(raw.reshape(1, -1), model.preprocessor)[0]
        payload = explain_row(model.booster, scaled, _background())
        explanation.payload = _sanitize(payload)
        explanation.output_space = payload["output_space"]
        explanation.status = "ready"
        explanation.error = None
        explanation.finished_at = utcnow()
        db.commit()
        return "ready"
    except Exception as exc:
        logger.exception("explanation %s failed", explanation_id)
        db.rollback()
        explanation = db.get(ShapExplanation, explanation_id)
        if explanation is not None:
            explanation.error = str(exc)[:2000]
            explanation.finished_at = utcnow()
            explanation.status = "failed" if explanation.attempts >= 5 else "queued"
            db.commit()
        return "error"
    finally:
        db.close()


def claim_and_process_one() -> bool:
    db = SessionLocal()
    try:
        explanation_id = db.scalar(select(ShapExplanation.id).where(ShapExplanation.status == "queued").limit(1))
    finally:
        db.close()
    if explanation_id is None:
        return False
    process_explanation(explanation_id)
    return True


def start_poller(stop: threading.Event) -> threading.Thread:
    def loop() -> None:
        while not stop.is_set():
            try:
                worked = claim_and_process_one()
            except Exception:
                logger.exception("explanation poller error")
                worked = False
            stop.wait(0.25 if worked else 0.8)

    thread = threading.Thread(target=loop, name="explain-poller", daemon=True)
    thread.start()
    return thread


def main() -> None:
    from redis import Redis
    from rq import Worker

    from app.core.config import settings

    logging.basicConfig(level=logging.INFO)
    stop = threading.Event()
    start_poller(stop)
    connection = Redis.from_url(settings.redis_url)
    while not stop.is_set():
        if not redis_available():
            time.sleep(2)
            continue
        try:
            Worker([QUEUE_NAME], connection=connection).work(with_scheduler=False)
        except Exception:
            logger.exception("rq worker stopped")
            time.sleep(2)


if __name__ == "__main__":
    main()
