"""Operational settings. The daily investigation cap cannot exceed 100."""

from __future__ import annotations

from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import APIError
from app.models.entities import SystemSetting, utcnow

DEFAULTS: dict[str, object] = {
    "fn_cost": 10.0,
    "fp_cost": 1.0,
    "decision_threshold": 0.1,
    "review_multiplier": 0.5,
    "critical_gap": 0.15,
    "psi_moderate": 0.10,
    "psi_significant": 0.25,
    "ks_alpha": 0.01,
    "ks_min_statistic": 0.05,
    "daily_alert_cap": 100,
    "operational_timezone": "UTC",
    "minutes_per_case": 20.0,
    "tier2_pr_auc_drop": 0.05,
    "tier2_cost_increase_ratio": 1.25,
}


def get_settings(db: Session) -> dict:
    merged = dict(DEFAULTS)
    for row in db.scalars(select(SystemSetting)).all():
        if isinstance(row.value, dict) and "value" in row.value:
            merged[row.key] = row.value["value"]
    return merged


def set_setting(db: Session, key: str, value, user_id: str | None) -> None:
    if key not in DEFAULTS:
        raise APIError(422, "unknown_setting", f"Unknown setting {key}.")
    if key == "daily_alert_cap" and int(value) > 100:
        raise APIError(422, "cap_exceeds_maximum", "The investigation cap cannot exceed 100 admissions per operational day.")
    if key == "operational_timezone":
        try:
            ZoneInfo(str(value))
        except Exception as exc:
            raise APIError(422, "invalid_timezone", "operational_timezone must be an IANA timezone name.") from exc
    row = db.get(SystemSetting, key)
    if row is None:
        db.add(SystemSetting(key=key, value={"value": value}, updated_at=utcnow(), updated_by=user_id))
    else:
        row.value = {"value": value}
        row.updated_at = utcnow()
        row.updated_by = user_id


def operational_today(timezone_name: str):
    return utcnow().astimezone(ZoneInfo(timezone_name)).date()
