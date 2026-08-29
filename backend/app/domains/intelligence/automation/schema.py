from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class AIModelRunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    run_id: int
    business_id: int
    prediction_type: str
    domain: str | None = None
    run_type: str
    request_id: str | None = None
    triggered_by: int | None = None
    insight_id: int | None = None
    status: str
    started_at: datetime | None = None
    completed_at: datetime | None = None
    duration_ms: int | None = None
    model_name: str | None = None
    model_version: str | None = None
    error_message: str | None = None
    run_metadata: dict[str, Any] | None = None
    created_at: datetime


class AIAccessRead(BaseModel):
    plan_name: str
    scheduled_ai: bool
    schedule_cadence: str
    on_demand_ai: bool
    on_demand_limit_per_day: int
    on_demand_cooldown_seconds: int
    enabled_models: list[str] = Field(default_factory=list)


class AISavedInsightRead(BaseModel):
    prediction_id: int
    prediction_type: str
    title: str | None = None
    status: str
    confidence_score: float | None = None
    risk_level: str | None = None
    generated_at: datetime
    model_name: str | None = None
    model_version: str | None = None
    prediction_result: dict[str, Any] = Field(default_factory=dict)


class AILatestDomainRead(BaseModel):
    domain: str
    access: AIAccessRead
    latest_generated_at: datetime | None = None
    insights: list[AISavedInsightRead] = Field(default_factory=list)


class AIRefreshRead(BaseModel):
    domain: str
    reused_recent_result: bool = False
    message: str
    runs: list[AIModelRunRead] = Field(default_factory=list)
    latest: AILatestDomainRead | None = None


class AISchedulerStatusRead(BaseModel):
    scheduler_enabled: bool
    timezone: str
    daily_schedule: str
    weekly_schedule: str
    access: AIAccessRead
    latest_run: AIModelRunRead | None = None
