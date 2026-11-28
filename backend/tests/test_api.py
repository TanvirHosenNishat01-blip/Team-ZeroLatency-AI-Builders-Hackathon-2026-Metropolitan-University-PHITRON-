"""API behavior against the real champion model and Postgres."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import numpy as np
import pytest

from app.database.session import SessionLocal
from app.models.entities import Alert, OverflowAlert, ShapExplanation, utcnow
from app.services.scoring import ScoreInput, score_many
from app.services.settings_store import get_settings
from app.workers.explain_worker import process_explanation
from fraudpulse.paths import SIM_FEATURES_NPZ, SIM_LABELS_NPY
from sqlalchemy import func, select


def _vector(index: int = 0, external_id: str | None = None, shift: float = 0.0):
    pool = np.load(SIM_FEATURES_NPZ)
    components = np.asarray(pool["v"][index], dtype=float).copy()
    if shift:
        components[:4] += shift
    return {
        "external_id": external_id,
        "amount": float(pool["amount"][index]),
        "dataset_time_seconds": float(pool["time"][index]),
        "components": [float(value) for value in components],
    }


def _high_index() -> int:
    pool = np.load(SIM_FEATURES_NPZ)
    labels = np.load(SIM_LABELS_NPY)
    fraud = np.flatnonzero(labels == 1)
    return int(fraud[0])


def test_auth_and_rbac(client, analyst, ops):
    assert client.get("/api/v1/analytics/overview").status_code == 401
    assert client.post("/api/v1/models/retrain", headers=analyst, json={"reason": "not allowed"}).status_code == 403
    assert client.get("/api/v1/transactions", headers=ops).status_code == 200
    assert client.patch("/api/v1/settings", headers=ops, json={"fn_cost": 12}).status_code == 403


def test_score_batch_duplicate_and_no_shap_on_path(client, analyst, monkeypatch):
    def boom(*_args, **_kwargs):
        raise AssertionError("TreeSHAP ran on the scoring path")

    monkeypatch.setattr("fraudpulse.explain.explain_row", boom)
    high = _high_index()
    low = _vector(400, "low-1")
    first = client.post("/api/v1/transactions/score", headers=analyst, json=_vector(high, "high-1"))
    assert first.status_code == 200, first.text
    body = first.json()
    assert body["admitted_to_queue"] is True
    assert body["recommendation"] in {"REVIEW", "DECLINE"}
    assert body["model_version"] == "xgboost_standard-v1"
    queued = client.get(f"/api/v1/explanations/{body['transaction_id']}", headers=analyst).json()
    assert queued["status"] == "queued"
    assert client.post("/api/v1/transactions/score", headers=analyst, json=_vector(high, "high-1")).status_code == 409
    batch = client.post(
        "/api/v1/transactions/score-batch",
        headers=analyst,
        json={"transactions": [low, {**low, "external_id": "low-2"}, {**low, "external_id": "low-2"}]},
    )
    assert batch.status_code == 200
    items = batch.json()["items"]
    assert [item["ok"] for item in items] == [True, True, False]
    assert items[2]["error"]["code"] == "duplicate_transaction"
    assert client.post("/api/v1/transactions/score", headers=analyst, json={**low, "external_id": "bad", "cvv": "123"}).status_code == 422


def test_worker_failure_keeps_the_event(client, analyst, monkeypatch):
    high = _high_index()
    scored = client.post("/api/v1/transactions/score", headers=analyst, json=_vector(high, "keep-1")).json()
    db = SessionLocal()
    explanation_id = db.scalar(select(ShapExplanation.id).where(ShapExplanation.transaction_id == scored["transaction_id"]))
    db.close()

    def boom(*_args, **_kwargs):
        raise RuntimeError("worker exploded")

    monkeypatch.setattr("app.workers.explain_worker.explain_row", boom)
    assert process_explanation(explanation_id) == "error"
    db = SessionLocal()
    explanation = db.get(ShapExplanation, explanation_id)
    alert = db.scalar(select(Alert).where(Alert.transaction_id == scored["transaction_id"]))
    assert explanation is not None
    assert explanation.status == "queued"
    assert explanation.attempts == 1
    assert alert is not None
    db.close()
    monkeypatch.undo()
    assert process_explanation(explanation_id) == "ready"
    ready = client.get(f"/api/v1/explanations/{scored['transaction_id']}", headers=analyst).json()
    assert ready["status"] == "ready"
    assert ready["payload"]["comparison"]["same_output_space"] is True


def test_daily_cap_and_concurrent_admission(clean):
    high = _high_index()
    config = get_settings(clean)

    def submit(start: int, count: int):
        session = SessionLocal()
        try:
            items = [
                ScoreInput(
                    external_id=f"cap-{start}-{offset}",
                    amount=10,
                    components=_vector(high)["components"],
                    dataset_time_seconds=_vector(high)["dataset_time_seconds"],
                    source="api",
                )
                for offset in range(count)
            ]
            score_many(session, items, config)
        finally:
            session.close()

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(lambda start: submit(start, 20), range(0, 160, 20)))
    alerts = clean.scalar(select(func.count()).select_from(Alert))
    overflow = clean.scalar(select(func.count()).select_from(OverflowAlert))
    clean.expire_all()
    alerts = clean.scalar(select(func.count()).select_from(Alert))
    overflow = clean.scalar(select(func.count()).select_from(OverflowAlert))
    assert alerts == 100
    assert overflow == 60


def test_delayed_labels_and_drift_language(client, ml):
    high = _high_index()
    for index in range(45):
        body = _vector(80 + index, f"drift-{index}", shift=3.0)
        response = client.post("/api/v1/transactions/score", headers=ml, json=body)
        assert response.status_code == 200, response.text
    txn = client.post("/api/v1/transactions/score", headers=ml, json=_vector(high, "label-me")).json()["transaction_id"]
    pending = client.post(
        "/api/v1/labels",
        headers=ml,
        json={"transaction_id": txn, "label": 0, "source": "chargeback", "mature_at": (utcnow() + timedelta(days=3)).isoformat()},
    )
    assert pending.status_code == 200
    assert pending.json()["pending"] is True
    drift = client.get("/api/v1/drift/status", headers=ml).json()
    assert drift["concept_drift_confirmed"] is False
    assert drift["auto_replace"] is False
    assert drift["tier2"]["pending_count"] >= 1
    assert "concept drift" not in drift["statement"].lower() or "not" in drift["statement"].lower()
    assert drift["tier1"]["status"] in {"moderate", "significant", "stable", "unknown"}


def test_investigation_note_does_not_write_a_label(client, analyst):
    high = _high_index()
    scored = client.post("/api/v1/transactions/score", headers=analyst, json=_vector(high, "case-1")).json()
    alerts = client.get("/api/v1/alerts", headers=analyst).json()
    alert_id = alerts["items"][0]["alert_id"]
    patched = client.patch(
        f"/api/v1/alerts/{alert_id}",
        headers=analyst,
        json={"status": "Confirmed Fraud", "note": "Reviewed the PCA contributions. Not a causal claim."},
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["status"] == "Confirmed Fraud"
    assert patched.json()["verified_label"] is None
    assert len(patched.json()["notes"]) == 1
    assert scored["transaction_id"] == patched.json()["transaction_id"]


def test_retrain_promote_and_rollback(client, ml):
    from fraudpulse.paths import CURRENT_JSON
    import json

    original = json.loads(CURRENT_JSON.read_text())
    created = client.post(
        "/api/v1/models/retrain",
        headers=ml,
        json={"reason": "benchmark candidate for the governance test", "max_rounds": 30, "use_benchmark_training_set": True},
    )
    assert created.status_code == 200, created.text
    version = created.json()["version"]
    assert created.json()["auto_replace"] is False
    assert created.json()["data_source"] == "benchmark"
    promoted = client.post(
        f"/api/v1/models/{version}/promote",
        headers=ml,
        json={"note": "test promote", "acknowledge_weaker_candidate": True},
    )
    assert promoted.status_code == 200, promoted.text
    assert client.get("/ready").json()["model_version"] == version
    rolled = client.post(f"/api/v1/models/{original['model_version']}/rollback", headers=ml)
    assert rolled.status_code == 200, rolled.text
    assert rolled.json()["version"] == original["model_version"]
    assert json.loads(CURRENT_JSON.read_text())["model_version"] == original["model_version"]
    assert client.get("/ready").json()["model_version"] == original["model_version"]


def test_batch_persists_every_row(client, analyst):
    low = _vector(400, "bulk-0")
    items = []
    for index in range(30):
        row = dict(low)
        row["external_id"] = f"bulk-{index}"
        items.append(row)
    response = client.post("/api/v1/transactions/score-batch", headers=analyst, json={"transactions": items})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["count"] == 30
    assert all(item["ok"] for item in body["items"])
    listed = client.get("/api/v1/transactions?limit=50", headers=analyst).json()
    assert listed["total"] >= 30


def test_users_hide_password_hash(client, ml):
    payload = client.get("/api/v1/users", headers=ml)
    assert payload.status_code == 200
    text = payload.text.lower()
    assert "password" not in text
    assert "hash" not in text


def test_retrain_without_mature_labels_is_refused(client, ml):
    refused = client.post(
        "/api/v1/models/retrain",
        headers=ml,
        json={"reason": "audit", "max_rounds": 20, "use_benchmark_training_set": False},
    )
    assert refused.status_code == 409
    assert refused.json()["error"]["code"] == "insufficient_mature_labels"


def test_simulation_is_labeled(client, ml):
    started = client.post(
        "/api/v1/simulation/start",
        headers=ml,
        json={"seed": 42, "scenario": "baseline", "volume": 6, "prevalence": 0.5, "label_delay_seconds": 3600, "mode": "offline_replay", "per_second": 50},
    )
    assert started.status_code == 200, started.text
    body = started.json()
    assert body["labeled_as"] == "simulation"
    assert body["status"] == "completed"
    assert body["scored"] == 6
    rows = client.get("/api/v1/transactions?source=simulation", headers=ml).json()
    assert rows["total"] == 6
    assert all(item["source"] == "simulation" for item in rows["items"])
