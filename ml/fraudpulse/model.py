"""Load and score the serialized booster. TreeSHAP is not called here."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import xgboost as xgb

from fraudpulse.constants import FEATURE_NAMES
from fraudpulse.paths import CURRENT_JSON, MODEL_META_JSON, MODEL_UBJ, PREPROCESSOR_JSON
from fraudpulse.preprocess import load_preprocessor, transform, vector_from_parts


class ScoringModel:
    def __init__(self, booster: xgb.Booster, preprocessor: dict, meta: dict):
        self.booster = booster
        self.preprocessor = preprocessor
        self.meta = meta
        self.version = str(meta["model_version"])
        self.threshold = float(meta["threshold"])
        self.feature_names = list(preprocessor["feature_names"])

    def transform_rows(self, raw_matrix: np.ndarray) -> np.ndarray:
        return transform(raw_matrix, self.preprocessor)

    def predict_proba(self, raw_matrix: np.ndarray) -> np.ndarray:
        scaled = self.transform_rows(raw_matrix)
        matrix = xgb.DMatrix(scaled, feature_names=self.feature_names)
        fraud = self.booster.predict(matrix)
        fraud = np.asarray(fraud, dtype=float).reshape(-1)
        return np.column_stack([1.0 - fraud, fraud])

    def score_parts(self, amount: float, time_seconds: float, components: np.ndarray) -> float:
        raw = vector_from_parts(amount, time_seconds, components)
        return float(self.predict_proba(raw.reshape(1, -1))[0, 1])


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def load_scoring_model(model_path: Path | None = None, preprocessor_path: Path | None = None, meta_path: Path | None = None) -> ScoringModel:
    if CURRENT_JSON.exists() and model_path is None:
        pointer = _read_json(CURRENT_JSON)
        model_path = Path(pointer["model_path"])
        preprocessor_path = Path(pointer["preprocessor_path"])
        meta_path = Path(pointer["meta_path"])
        if not model_path.is_absolute():
            root = CURRENT_JSON.parents[1]
            model_path = root / model_path
            preprocessor_path = root / preprocessor_path
            meta_path = root / meta_path
    model_path = model_path or MODEL_UBJ
    preprocessor_path = preprocessor_path or PREPROCESSOR_JSON
    meta_path = meta_path or MODEL_META_JSON
    booster = xgb.Booster()
    booster.load_model(str(model_path))
    booster.feature_names = list(FEATURE_NAMES)
    return ScoringModel(booster, load_preprocessor(preprocessor_path), _read_json(meta_path))
