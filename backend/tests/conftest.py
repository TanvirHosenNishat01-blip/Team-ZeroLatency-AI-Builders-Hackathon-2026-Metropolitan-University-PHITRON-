import os

os.environ["DATABASE_URL"] = "postgresql+psycopg://fraudpulse:fraudpulse@127.0.0.1:5432/fraudpulse_test"
os.environ["EXPLAIN_POLLER"] = "false"
os.environ["AUTO_SEED"] = "false"
os.environ["RATE_LIMIT_PER_MINUTE"] = "100000"
os.environ["LOGIN_RATE_LIMIT_PER_MINUTE"] = "100000"
os.environ["JWT_SECRET"] = "test-secret-not-production"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.database.session import SessionLocal
from app.main import app
from app.services.seed import seed_demo


@pytest.fixture(scope="session", autouse=True)
def _champion():
    from app.core.runtime import set_model
    from fraudpulse.model import load_scoring_model

    set_model(load_scoring_model())


@pytest.fixture(scope="session")
def client():
    db = SessionLocal()
    try:
        seed_demo(db)
    finally:
        db.close()
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def clean(db):
    db.execute(
        text(
            """
            TRUNCATE TABLE
                investigation_notes,
                shap_explanations,
                overflow_alerts,
                alerts,
                verified_labels,
                predictions,
                transactions,
                drift_events,
                audit_logs,
                latency_benchmarks,
                simulation_runs,
                daily_alert_admission_counters
            RESTART IDENTITY CASCADE
            """
        )
    )
    db.commit()
    yield db


def auth_header(client: TestClient, email: str, password: str) -> dict[str, str]:
    response = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture()
def analyst(client, clean):
    return auth_header(client, "analyst@fraudpulse.local", "demo-analyst-pass")


@pytest.fixture()
def ml(client, clean):
    return auth_header(client, "ml@fraudpulse.local", "demo-ml-pass")


@pytest.fixture()
def ops(client, clean):
    return auth_header(client, "ops@fraudpulse.local", "demo-ops-pass")
