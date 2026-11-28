"""Queue TreeSHAP. This module does not compute it."""

from __future__ import annotations

import logging

from redis import Redis
from rq import Queue

from app.core.config import settings

logger = logging.getLogger("fraudpulse.explain")
QUEUE_NAME = "fraudpulse-explain"


def redis_available() -> bool:
    try:
        client = Redis.from_url(settings.redis_url, socket_connect_timeout=0.3, socket_timeout=0.3)
        return bool(client.ping())
    except Exception:
        return False


def _queue() -> Queue:
    client = Redis.from_url(settings.redis_url, socket_connect_timeout=0.3, socket_timeout=0.3)
    return Queue(QUEUE_NAME, connection=client)


def enqueue_explanation(explanation_id: str) -> bool:
    """Best-effort dispatch. A failure leaves the database row queued."""
    return enqueue_many([explanation_id]) == 1


def enqueue_many(explanation_ids: list[str]) -> int:
    """One Redis connection for the whole batch. Rows stay queued if dispatch fails."""
    if not explanation_ids:
        return 0
    try:
        queue = _queue()
        for explanation_id in explanation_ids:
            queue.enqueue(
                "app.workers.explain_worker.process_explanation",
                explanation_id,
                job_timeout=180,
                result_ttl=500,
                failure_ttl=500,
            )
        return len(explanation_ids)
    except Exception:
        logger.warning("%s explanations stayed queued because Redis dispatch failed", len(explanation_ids))
        return 0
