"""Latency measurements. Model-only and full service timings are stored separately."""

from __future__ import annotations

import json
import os
import platform
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import xgboost as xgb
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.runtime import get_model
from app.models.entities import LatencyBenchmark
from app.services.decisions import decide
from app.services.scoring import ScoreInput, score_many
from app.services.settings_store import get_settings
from fraudpulse.paths import SIM_FEATURES_NPZ
from fraudpulse.preprocess import transform, vector_from_parts


def _hardware() -> dict:
    return {
        "platform": platform.platform(),
        "python": platform.python_version(),
        "cpu_count": os.cpu_count(),
        "machine": platform.machine(),
    }


def _stats(samples: list[float], batch_size: int, failures: int) -> dict:
    arr = np.asarray(samples, dtype=float)
    mean = float(arr.mean()) if len(arr) else None
    return {
        "n": int(len(arr)),
        "mean_ms": mean,
        "median_ms": float(np.median(arr)) if len(arr) else None,
        "p95_ms": float(np.percentile(arr, 95)) if len(arr) else None,
        "p99_ms": float(np.percentile(arr, 99)) if len(arr) else None,
        "max_ms": float(arr.max()) if len(arr) else None,
        "tps": None if not mean else float(batch_size / (mean / 1000.0)),
        "failure_rate": float(failures / max(len(arr), 1)),
    }


def _matrix(batch_size: int) -> np.ndarray:
    pool = np.load(SIM_FEATURES_NPZ)
    # Skip the leading fraud block so a benchmark does not depend on rare scores.
    start = 80
    rows = []
    count = len(pool["amount"])
    for offset in range(batch_size):
        index = (start + offset) % count
        rows.append(vector_from_parts(float(pool["amount"][index]), float(pool["time"][index]), pool["v"][index]))
    return np.vstack(rows)


def _record(db: Session, stage: str, batch_size: int, concurrency: int, cold: bool, samples: list[float], failures: int, config: dict) -> dict:
    stats = _stats(samples, batch_size, failures)
    db.add(
        LatencyBenchmark(
            batch_size=batch_size,
            concurrency=concurrency,
            cold=cold,
            stage=stage,
            n=stats["n"],
            mean_ms=stats["mean_ms"] or 0,
            median_ms=stats["median_ms"] or 0,
            p95_ms=stats["p95_ms"] or 0,
            p99_ms=stats["p99_ms"] or 0,
            max_ms=stats["max_ms"] or 0,
            tps=stats["tps"],
            failure_rate=stats["failure_rate"],
            hardware=_hardware(),
            config=config,
        )
    )
    return {"stage": stage, "batch_size": batch_size, "concurrency": concurrency, "cold": cold, **stats}


def run_benchmarks(db: Session, repeats: int = 30, service_repeats: int = 5) -> dict:
    model = get_model()
    if model is None:
        from app.core.errors import APIError

        raise APIError(503, "model_unavailable", "No champion model is loaded.")
    config = get_settings(db)
    hardware = _hardware()
    stored = []
    raw_100 = _matrix(100)
    scaled_100 = transform(raw_100, model.preprocessor)
    for batch_size in (1, 10, 50, 100):
        raw = raw_100[:batch_size]
        scaled = scaled_100[:batch_size]
        pre_samples, pre_fail = [], 0
        inf_samples, inf_fail = [], 0
        dec_samples, dec_fail = [], 0
        ser_samples, ser_fail = [], 0
        for _ in range(repeats):
            started = time.perf_counter()
            try:
                transformed = transform(raw, model.preprocessor)
            except Exception:
                pre_fail += 1
                transformed = scaled
            pre_samples.append((time.perf_counter() - started) * 1000)
            started = time.perf_counter()
            try:
                scores = np.asarray(model.booster.predict(xgb.DMatrix(transformed, feature_names=model.feature_names)), dtype=float)
            except Exception:
                inf_fail += 1
                scores = np.zeros(batch_size)
            inf_samples.append((time.perf_counter() - started) * 1000)
            started = time.perf_counter()
            try:
                for score in scores:
                    decide(float(score), config)
            except Exception:
                dec_fail += 1
            dec_samples.append((time.perf_counter() - started) * 1000)
            payload = {"fraud_score": float(scores[0]), "batch_size": batch_size, "model_version": model.version}
            started = time.perf_counter()
            try:
                json.dumps(payload)
            except Exception:
                ser_fail += 1
            ser_samples.append((time.perf_counter() - started) * 1000)
        base = {"repeats": repeats, "includes_tree_shap": False, "hardware": hardware}
        stored.append(_record(db, "preprocess", batch_size, 1, False, pre_samples, pre_fail, base))
        stored.append(_record(db, "inference", batch_size, 1, False, inf_samples, inf_fail, base))
        stored.append(_record(db, "decision", batch_size, 1, False, dec_samples, dec_fail, base))
        stored.append(_record(db, "serialization", batch_size, 1, False, ser_samples, ser_fail, base))

    # Cold load of the booster, then one batch-1 score. Load time is separate from score time.
    from fraudpulse.paths import MODEL_UBJ

    started = time.perf_counter()
    cold_booster = xgb.Booster()
    cold_booster.load_model(str(MODEL_UBJ))
    load_ms = (time.perf_counter() - started) * 1000
    raw = raw_100[:1]
    scaled = transform(raw, model.preprocessor)
    started = time.perf_counter()
    cold_booster.predict(xgb.DMatrix(scaled, feature_names=model.feature_names))
    cold_score_ms = (time.perf_counter() - started) * 1000
    stored.append(_record(db, "cold_load", 1, 1, True, [load_ms], 0, {"note": "Booster load from disk. Not part of the warm score path."}))
    stored.append(_record(db, "cold_inference", 1, 1, True, [cold_score_ms], 0, {"note": "First predict after a fresh load."}))

    # Concurrent warm inference.
    def infer_50():
        model.booster.predict(xgb.DMatrix(scaled_100[:50], feature_names=model.feature_names))

    for workers in (1, 4):
        samples = []
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for _ in range(10):
                started = time.perf_counter()
                list(pool.map(lambda _: infer_50(), range(workers)))
                samples.append((time.perf_counter() - started) * 1000)
        stored.append(
            _record(
                db,
                "inference_concurrent_wall",
                50,
                workers,
                False,
                samples,
                0,
                {"note": "Wall time to finish `workers` parallel batch-50 inferences.", "workers": workers},
            )
        )

    db.commit()
    # Full service path, benchmark source, so the daily cap is not consumed.
    # A separate session keeps a failed score from rolling back the measurements above.
    from app.database.session import SessionLocal

    pool = np.load(SIM_FEATURES_NPZ)
    for batch_size in (1, 10, 50, 100):
        samples = []
        failures = 0
        for _ in range(service_repeats):
            items = [
                ScoreInput(
                    external_id=f"bench-{batch_size}-{time.time_ns()}-{offset}",
                    amount=float(pool["amount"][80 + offset]),
                    components=[float(value) for value in pool["v"][80 + offset]],
                    dataset_time_seconds=float(pool["time"][80 + offset]),
                    source="benchmark",
                )
                for offset in range(batch_size)
            ]
            started = time.perf_counter()
            session = SessionLocal()
            try:
                score_many(session, items, config)
            except Exception:
                failures += 1
                session.rollback()
            finally:
                session.close()
            samples.append((time.perf_counter() - started) * 1000)
        stored.append(
            _record(
                db,
                "full_service_db",
                batch_size,
                1,
                False,
                samples,
                failures,
                {"note": "In-process score_many including the database commit. Source=benchmark, so the queue cap is not consumed. HTTP overhead is not included.", "includes_tree_shap": False, "repeats": service_repeats},
            )
        )
    db.commit()
    return {"hardware": hardware, "results": stored, "target_p95_ms": 50, "target_note": "Acceptance target is P95 end-to-end scoring under 50 ms. full_service_db is not HTTP. HTTP numbers come from scripts/benchmark_latency.py."}


def list_benchmarks(db: Session, limit: int = 200) -> list[dict]:
    rows = db.scalars(select(LatencyBenchmark).order_by(LatencyBenchmark.created_at.desc()).limit(limit)).all()
    return [
        {
            "id": row.id,
            "created_at": row.created_at,
            "batch_size": row.batch_size,
            "concurrency": row.concurrency,
            "cold": row.cold,
            "stage": row.stage,
            "n": row.n,
            "mean_ms": row.mean_ms,
            "median_ms": row.median_ms,
            "p95_ms": row.p95_ms,
            "p99_ms": row.p99_ms,
            "max_ms": row.max_ms,
            "tps": row.tps,
            "failure_rate": row.failure_rate,
            "hardware": row.hardware,
            "config": row.config,
        }
        for row in rows
    ]
