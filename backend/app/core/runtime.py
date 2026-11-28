"""Process-wide model handle. Scoring reads it; promote replaces it."""

from __future__ import annotations

import threading


class Runtime:
    def __init__(self) -> None:
        self.model = None
        self.lock = threading.RLock()
        self.poller_stop = threading.Event()


runtime = Runtime()


def get_model():
    with runtime.lock:
        return runtime.model


def set_model(model) -> None:
    with runtime.lock:
        runtime.model = model
