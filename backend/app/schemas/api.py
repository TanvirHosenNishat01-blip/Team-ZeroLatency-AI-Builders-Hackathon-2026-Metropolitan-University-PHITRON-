"""Request and response schemas. Unknown fields are rejected, including PAN or CVV."""

from __future__ import annotations

import math
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

RiskLevel = Literal["low", "medium", "high", "critical"]
Recommendation = Literal["APPROVE", "REVIEW", "DECLINE"]
AlertStatus = Literal[
    "New",
    "Under Investigation",
    "Confirmed Fraud",
    "Legitimate Transaction",
    "Escalated",
    "Closed",
]


class APIModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LoginRequest(APIModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=200)


class ScoreRequest(APIModel):
    external_id: str | None = Field(default=None, max_length=64)
    amount: float = Field(ge=0, le=1_000_000)
    event_time: datetime | None = None
    dataset_time_seconds: float | None = Field(default=None, ge=0, le=10_000_000)
    components: list[float] = Field(min_length=28, max_length=28)
    channel: str | None = Field(default=None, max_length=32)

    @field_validator("components")
    @classmethod
    def finite_components(cls, value: list[float]) -> list[float]:
        if any(not math.isfinite(item) for item in value):
            raise ValueError("components must be finite numbers")
        return value

    @field_validator("amount")
    @classmethod
    def finite_amount(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("amount must be finite")
        return value


class ScoreBatchRequest(APIModel):
    transactions: list[ScoreRequest] = Field(min_length=1, max_length=500)


class AlertPatch(APIModel):
    status: AlertStatus | None = None
    assignee_id: str | None = None
    note: str | None = Field(default=None, max_length=4000)


class LabelRequest(APIModel):
    transaction_id: str
    label: Literal[0, 1]
    source: str = Field(min_length=2, max_length=64)
    mature_at: datetime | None = None
    is_simulation: bool = False


class SettingsPatch(APIModel):
    fn_cost: float | None = Field(default=None, gt=0, le=10_000)
    fp_cost: float | None = Field(default=None, gt=0, le=10_000)
    decision_threshold: float | None = Field(default=None, gt=0, lt=1)
    review_multiplier: float | None = Field(default=None, gt=0, le=1)
    critical_gap: float | None = Field(default=None, ge=0, le=0.9)
    psi_moderate: float | None = Field(default=None, gt=0, lt=1)
    psi_significant: float | None = Field(default=None, gt=0, lt=2)
    ks_alpha: float | None = Field(default=None, gt=0, lt=1)
    ks_min_statistic: float | None = Field(default=None, ge=0, le=1)
    daily_alert_cap: int | None = Field(default=None, ge=1, le=100)
    operational_timezone: str | None = None
    minutes_per_case: float | None = Field(default=None, gt=0, le=240)


class RetrainRequest(APIModel):
    reason: str = Field(min_length=3, max_length=500)
    max_rounds: int = Field(default=80, ge=20, le=200)
    use_benchmark_training_set: bool = False


class PromoteRequest(APIModel):
    acknowledge_weaker_candidate: bool = False
    acknowledge_different_population: bool = False
    note: str | None = Field(default=None, max_length=1000)


class SimulationStart(APIModel):
    seed: int = 42
    scenario: Literal["baseline", "covariate_shift", "conditional_drift", "benchmark_replay"] = "baseline"
    volume: int = Field(default=40, ge=1, le=2000)
    prevalence: float = Field(default=0.08, ge=0, le=0.5)
    label_delay_seconds: float = Field(default=20, ge=0, le=86_400)
    per_second: float = Field(default=8, gt=0, le=200)
    mode: Literal["live", "offline_replay"] = "live"


class CreateUserRequest(APIModel):
    email: str = Field(min_length=3, max_length=255)
    full_name: str = Field(min_length=2, max_length=255)
    password: str = Field(min_length=8, max_length=200)
    role: Literal["payment_ops", "fraud_analyst", "ml_engineer"]


class ScoreResponse(APIModel):
    transaction_id: str
    external_id: str | None
    fraud_score: float
    risk_level: RiskLevel
    recommendation: Recommendation
    threshold: float
    model_version: str
    scoring_latency_ms: float
    admitted_to_queue: bool
    overflow: bool
    timestamp: datetime
    source: str
