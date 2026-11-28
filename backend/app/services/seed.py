"""Idempotent demo seed. Accounts are local and labeled as demos."""

from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.entities import Experiment, ModelVersion, Role, SystemSetting, User
from app.services.settings_store import DEFAULTS, set_setting
from fraudpulse.paths import EXPERIMENT_LOG, MODEL_META_JSON, MODEL_UBJ, PREPROCESSOR_JSON, ROOT

DEMO_USERS = [
    ("ops@fraudpulse.local", "demo-ops-pass", "Demo Payment Operations", "payment_ops", "Monitor transactions, recommendations, and operations stats."),
    ("analyst@fraudpulse.local", "demo-analyst-pass", "Demo Fraud Analyst", "fraud_analyst", "Work the investigation queue, notes, and explanations."),
    ("ml@fraudpulse.local", "demo-ml-pass", "Demo ML Engineer", "ml_engineer", "Drift, model registry, thresholds, and promotion."),
]


def seed_demo(db: Session) -> None:
    roles = {row.name: row for row in db.scalars(select(Role)).all()}
    for _, _, _, role_name, description in DEMO_USERS:
        if role_name not in roles:
            role = Role(name=role_name, description=description)
            db.add(role)
            db.flush()
            roles[role_name] = role
    for email, password, full_name, role_name, _ in DEMO_USERS:
        if db.scalar(select(User).where(User.email == email)) is None:
            db.add(
                User(
                    email=email,
                    full_name=full_name,
                    password_hash=hash_password(password),
                    role_id=roles[role_name].id,
                    is_active=True,
                )
            )
    meta = json.loads(MODEL_META_JSON.read_text(encoding="utf-8"))
    version = meta["model_version"]
    if db.scalar(select(ModelVersion).where(ModelVersion.version == version)) is None:
        db.add(
            ModelVersion(
                version=version,
                status="champion",
                algorithm="xgboost",
                artifact_path=str(MODEL_UBJ.relative_to(ROOT)),
                preprocessor_path=str(PREPROCESSOR_JSON.relative_to(ROOT)),
                meta_path=str(MODEL_META_JSON.relative_to(ROOT)),
                dataset_version=meta["dataset"]["sha256"][:16],
                training_config=meta["fit"],
                metrics={
                    "validation": meta["validation_metrics"],
                    "test": meta["test_metrics"],
                    "selection_reason": meta["selection_reason"],
                    "threshold": meta["threshold"],
                },
                threshold=float(meta["threshold"]),
                data_source="benchmark",
                promotion_report={"note": "Initial champion from the benchmark training run."},
            )
        )
    if db.scalar(select(Experiment).limit(1)) is None and EXPERIMENT_LOG.exists():
        log = json.loads(EXPERIMENT_LOG.read_text(encoding="utf-8"))
        for row in log["comparison"]:
            db.add(
                Experiment(
                    name=row["name"],
                    model_version=version,
                    dataset_version=log["dataset"]["sha256"][:16],
                    metrics={
                        "selected": row["selected"],
                        "threshold": row["threshold"],
                        "threshold_source": row["threshold_source"],
                        "validation_pr_auc": row["validation"]["pr_auc"],
                        "test_pr_auc": row["test"]["pr_auc"],
                        "test_roc_auc": row["test"]["roc_auc"],
                        "test_precision": row["test"]["precision"],
                        "test_recall": row["test"]["recall"],
                        "test_f1": row["test"]["f1"],
                        "test_f2": row["test"]["f2"],
                        "test_mcc": row["test"]["mcc"],
                        "test_cost": row["test"]["financial_cost"],
                        "precision_at_100": row["test"]["precision_at_100"],
                        "recall_at_100": row["test"]["recall_at_100"],
                        "fit_seconds": row["fit_seconds"],
                    },
                )
            )
    existing_keys = {row.key for row in db.scalars(select(SystemSetting)).all()}
    if "decision_threshold" not in existing_keys:
        set_setting(db, "decision_threshold", float(meta["threshold"]), None)
        set_setting(db, "fn_cost", float(meta["fn_cost"]), None)
        set_setting(db, "fp_cost", float(meta["fp_cost"]), None)
        for key, value in DEFAULTS.items():
            if key not in {"decision_threshold", "fn_cost", "fp_cost"}:
                set_setting(db, key, value, None)
    db.commit()
