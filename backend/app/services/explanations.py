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


def enqueue_explanation(explanation_id: str) -> bool:
    """Best-effort dispatch. A failure leaves the database row queued."""
    try:
        client = Redis.from_url(settings.redis_url, socket_connect_timeout=0.3, socket_timeout=0.3)
        queue = Queue(QUEUE_NAME, connection=client)
        queue.enqueue(
            "app.workers.explain_worker.process_explanation",
            explanation_id,
            job_timeout=180,
            result_ttl=500,
            failure_ttl=500,
        )
        return True
    except Exception:
        logger.warning("explanation %s stayed queued because Redis dispatch failed", explanation_id)
        return False
