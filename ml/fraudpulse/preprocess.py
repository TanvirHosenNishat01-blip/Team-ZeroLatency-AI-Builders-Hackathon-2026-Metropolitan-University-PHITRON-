"""Authorization-time features. Fit statistics come from the training split only.

V1–V28 are already principal components in the public dataset. They are passed
through unchanged. We do not refit PCA. Only log1p(amount) is standardized.
Hour-of-day is derived from the transaction timestamp (seconds modulo one day
in the benchmark file, or the event timestamp in the API).
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from fraudpulse.constants import FEATURE_NAMES, V_COLUMNS


def hour_cycle(seconds: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    hour = (np.asarray(seconds, dtype=float) % 86400.0) / 3600.0
    angle = 2.0 * np.pi * hour / 24.0
    return np.sin(angle), np.cos(angle)


def frame_to_matrix(df: pd.DataFrame) -> np.ndarray:
    log_amount = np.log1p(df["Amount"].to_numpy(dtype=float))
    hour_sin, hour_cos = hour_cycle(df["Time"].to_numpy(dtype=float))
    components = df[V_COLUMNS].to_numpy(dtype=float)
    return np.column_stack([log_amount, hour_sin, hour_cos, components])


def vector_from_parts(amount: float, time_seconds: float, components: np.ndarray) -> np.ndarray:
    log_amount = np.log1p(float(amount))
    hour_sin, hour_cos = hour_cycle(np.array([time_seconds], dtype=float))
    row = np.empty(len(FEATURE_NAMES), dtype=float)
    row[0] = log_amount
    row[1] = hour_sin[0]
    row[2] = hour_cos[0]
    row[3:] = np.asarray(components, dtype=float).reshape(-1)
    if row.shape[0] != 31:
        raise ValueError("expected 28 PCA components")
    return row


def fit_preprocessor(x_train: np.ndarray) -> dict:
    column = x_train[:, 0]
    mean = float(np.mean(column))
    std = float(np.std(column))
    if std < 1e-8:
        std = 1.0
    return {
        "feature_names": list(FEATURE_NAMES),
        "log_amount_mean": mean,
        "log_amount_std": std,
        "scaled_columns": ["log_amount"],
        "passthrough": ["hour_sin", "hour_cos", *V_COLUMNS],
    }


def transform(x: np.ndarray, preprocessor: dict) -> np.ndarray:
    out = np.array(x, dtype=float, copy=True)
    if out.ndim == 1:
        out = out.reshape(1, -1)
    mean = float(preprocessor["log_amount_mean"])
    std = float(preprocessor["log_amount_std"])
    out[:, 0] = (out[:, 0] - mean) / std
    return out


def save_preprocessor(preprocessor: dict, path: Path) -> None:
    path.write_text(json.dumps(preprocessor, indent=2), encoding="utf-8")


def load_preprocessor(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))
