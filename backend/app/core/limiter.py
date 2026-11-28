"""Single-process rate limit for the demo. It is not a distributed gateway limit."""

from __future__ import annotations

import time
from collections import defaultdict, deque

from app.core.errors import APIError

_BUCKETS: dict[str, deque] = defaultdict(deque)


def hit(key: str, limit: int, window_seconds: float = 60.0) -> None:
    now = time.monotonic()
    bucket = _BUCKETS[key]
    while bucket and now - bucket[0] > window_seconds:
        bucket.popleft()
    if len(bucket) >= limit:
        raise APIError(429, "rate_limited", "Too many requests. Try again shortly.")
    bucket.append(now)
