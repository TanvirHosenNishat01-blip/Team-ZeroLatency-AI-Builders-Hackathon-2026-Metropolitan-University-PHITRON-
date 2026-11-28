"""Deterministic simulated streams. Scores come from the champion model.

Labels are attached after scoring and can mature later. They are never passed
into the scorer. Every run is marked as simulation.
"""

from __future__ import annotations

import threading
import time
from datetime import timedelta

import numpy as np
from sqlalchemy.orm import Session

from app.core.errors import APIError
from app.database.session import SessionLocal
from app.models.entities import SimulationRun, VerifiedLabel, utcnow
from app.services.scoring import ScoreInput, score_many
from app.services.settings_store import get_settings
from fraudpulse.paths import SIM_FEATURES_NPZ, SIM_LABELS_NPY

_LOCK = threading.RLock()
_STATE = {"thread": None, "stop": threading.Event(), "run_id": None}


def _pool():
    features = np.load(SIM_FEATURES_NPZ)
    labels = np.load(SIM_LABELS_NPY)
    return features, labels


def _indices(features, labels, body) -> np.ndarray:
    rng = np.random.default_rng(body.seed)
    if body.scenario == "benchmark_replay":
        order = np.argsort(features["pool_index"])
        return order[: body.volume]
    fraud = np.flatnonzero(labels == 1)
    legit = np.flatnonzero(labels == 0)
    n_fraud = min(body.volume, int(round(body.volume * body.prevalence)))
    chosen_fraud = rng.choice(fraud, size=n_fraud, replace=n_fraud > len(fraud))
    chosen_legit = rng.choice(legit, size=body.volume - n_fraud, replace=(body.volume - n_fraud) > len(legit))
    mixed = np.concatenate([chosen_fraud, chosen_legit]) if body.volume else np.array([], dtype=int)
    return rng.permutation(mixed)


def _run(run_id: str, body) -> None:
    features, labels = _pool()
    indices = _indices(features, labels, body)
    db = SessionLocal()
    try:
        for step, index in enumerate(indices):
            if _STATE["stop"].is_set():
                run = db.get(SimulationRun, run_id)
                run.status = "stopped"
                run.stopped_at = utcnow()
                db.commit()
                return
            components = np.asarray(features["v"][index], dtype=float).copy()
            original_label = int(labels[index])
            if body.scenario == "covariate_shift":
                components[:4] = components[:4] + 2.0
            released = original_label
            if body.scenario == "conditional_drift" and original_label == 0 and components[13] < -2.5:
                released = 1
            config = get_settings(db)
            result, _wall = score_many(
                db,
                [
                    ScoreInput(
                        external_id=f"sim-{run_id[:8]}-{step}",
                        amount=float(features["amount"][index]),
                        components=[float(value) for value in components],
                        dataset_time_seconds=float(features["time"][index]),
                        source="simulation",
                        channel="simulation",
                        simulation_run_id=run_id,
                    )
                ],
                config,
            )
            # The label is written after the score returns. score_many does not receive it.
            item = result[0]
            if item.get("ok"):
                mature_at = utcnow() + timedelta(seconds=float(body.label_delay_seconds))
                db.add(
                    VerifiedLabel(
                        transaction_id=item["result"]["transaction_id"],
                        label=int(released),
                        source=f"simulation:{body.scenario}",
                        is_simulation=True,
                        mature_at=mature_at,
                    )
                )
            run = db.get(SimulationRun, run_id)
            run.scored = step + 1
            db.commit()
            if body.mode == "live" and body.per_second > 0:
                time.sleep(1.0 / float(body.per_second))
        run = db.get(SimulationRun, run_id)
        run.status = "completed"
        run.stopped_at = utcnow()
        db.commit()
    except Exception as exc:
        db.rollback()
        run = db.get(SimulationRun, run_id)
        if run is not None:
            run.status = "failed"
            run.stopped_at = utcnow()
            config = dict(run.config)
            config["error"] = str(exc)[:1000]
            run.config = config
            db.commit()
    finally:
        db.close()
        with _LOCK:
            _STATE["thread"] = None
            _STATE["run_id"] = None


def start_simulation(db: Session, body) -> dict:
    with _LOCK:
        thread = _STATE["thread"]
        if thread is not None and thread.is_alive():
            raise APIError(409, "simulation_running", "A simulation is already running.")
        _STATE["stop"].clear()
        run = SimulationRun(
            status="running",
            seed=body.seed,
            scenario=body.scenario,
            volume=body.volume,
            prevalence=body.prevalence,
            label_delay_seconds=body.label_delay_seconds,
            per_second=body.per_second,
            mode=body.mode,
            scored=0,
            config={
                "labeled_as": "simulation",
                "covariate_shift": "V1-V4 += 2 when scenario is covariate_shift",
                "conditional_drift": "If scenario is conditional_drift, V14 < -2.5 and the original label is legitimate, the released label is fraud. Features sent to the model are not changed by that rule.",
                "streaming_cap": "Admission is first-come among high-risk scores until the daily cap. A live stream cannot know the final top 100 of an unfinished day, and active investigations are not evicted.",
            },
        )
        db.add(run)
        db.commit()
        db.refresh(run)
        run_id = run.id
        snapshot = _public(run)
        db.commit()
        if body.mode != "offline_replay":
            worker = threading.Thread(target=_run, args=(run_id, body), daemon=True)
            _STATE["thread"] = worker
            _STATE["run_id"] = run_id
            worker.start()
            return snapshot
        _STATE["run_id"] = run_id
    if body.mode == "offline_replay":
        _run(run_id, body)
        check = SessionLocal()
        try:
            fresh = check.get(SimulationRun, run_id)
            return _public(fresh)
        finally:
            check.close()
    return snapshot


def stop_simulation(db: Session) -> dict:
    _STATE["stop"].set()
    run_id = _STATE["run_id"]
    if run_id is None:
        latest = db.query(SimulationRun).order_by(SimulationRun.started_at.desc()).first()
        if latest is None:
            raise APIError(409, "not_running", "No simulation run exists.")
        return _public(latest)
    return {"run_id": run_id, "status": "stopping"}


def simulation_status(db: Session) -> dict:
    run_id = _STATE["run_id"]
    if run_id:
        run = db.get(SimulationRun, run_id)
        if run is not None:
            payload = _public(run)
            payload["thread_alive"] = bool(_STATE["thread"] and _STATE["thread"].is_alive())
            return payload
    latest = db.query(SimulationRun).order_by(SimulationRun.started_at.desc()).first()
    if latest is None:
        return {"status": "idle", "labeled_as": "simulation"}
    payload = _public(latest)
    payload["thread_alive"] = False
    return payload


def _public(run: SimulationRun) -> dict:
    return {
        "run_id": run.id,
        "status": run.status,
        "seed": run.seed,
        "scenario": run.scenario,
        "volume": run.volume,
        "prevalence": run.prevalence,
        "label_delay_seconds": run.label_delay_seconds,
        "per_second": run.per_second,
        "mode": run.mode,
        "scored": run.scored,
        "config": run.config,
        "started_at": run.started_at,
        "stopped_at": run.stopped_at,
        "labeled_as": "simulation",
    }
