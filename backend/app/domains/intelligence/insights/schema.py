from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


PredictionType = Literal[
    "SALES_FORECAST",
    "DEMAND_FORECAST",
    "STOCK_RECOMMENDATION",
    "BUSINESS_SCORE",
    "FEEDBACK_SENTIMENT",
    "EXTERNAL_RISK",
    "FINANCIAL_ANOMALY",
    "SUPPLIER_LEAD_TIME",
    "DYNAMIC_REORDER",
    "INVENTORY_MOVEMENT",
    "EVENT_AWARE_PLANNING",
    "FULL_AI_REVIEW",
]


class AISalesForecastRequest(BaseModel):
    horizon_days: int = Field(default=7, ge=1, le=90)
    start_date: date | None = None




class AIDemandForecastRequest(BaseModel):
    horizon_days: int = Field(default=14, ge=1, le=60)
    start_date: date | None = None
    inventory_id: int | None = None
    max_items: int = Field(default=25, ge=1, le=100)


class AIStockRecommendationRequest(BaseModel):
    horizon_days: int = Field(default=14, ge=1, le=60)
    lead_time_days: int = Field(default=7, ge=1, le=90)
    safety_days: int = Field(default=3, ge=0, le=30)
    inventory_id: int | None = None
    max_items: int = Field(default=25, ge=1, le=100)


class AIBusinessPerformanceRequest(BaseModel):
    lookback_days: int = Field(default=90, ge=30, le=365)


class AIFeedbackSentimentRequest(BaseModel):
    days: int = Field(default=365, ge=1, le=3650)


class AIExternalRiskRequest(BaseModel):
    start_date: date | None = None
    horizon_days: int = Field(default=30, ge=1, le=90)


class AIFinancialAnomalyRequest(BaseModel):
    lookback_days: int = Field(default=365, ge=30, le=3650)
    max_results: int = Field(default=20, ge=1, le=100)


class AISupplierLeadTimeRequest(BaseModel):
    supplier_id: int | None = None
    inventory_id: int | None = None
    history_days: int = Field(default=1095, ge=30, le=3650)
    max_suppliers: int = Field(default=25, ge=1, le=100)


class AIInventoryMovementRequest(BaseModel):
    lookback_days: int = Field(default=365, ge=30, le=3650)
    inventory_id: int | None = None
    max_items: int = Field(default=100, ge=1, le=500)


class AIDynamicReorderRequest(BaseModel):
    horizon_days: int = Field(default=30, ge=1, le=90)
    service_level: float = Field(default=0.95, ge=0.80, le=0.999)
    inventory_id: int | None = None
    max_items: int = Field(default=25, ge=1, le=200)


class AIEventAwarePlanningRequest(BaseModel):
    horizon_days: int = Field(default=60, ge=7, le=120)
    reference_date: date | None = None
    max_events: int = Field(default=5, ge=1, le=12)
    max_items: int = Field(default=25, ge=1, le=200)
    inventory_id: int | None = None


class AIFullMLRequest(BaseModel):
    sales_horizon_days: int = Field(default=7, ge=1, le=90)
    demand_horizon_days: int = Field(default=14, ge=1, le=60)
    stock_lead_time_days: int = Field(default=7, ge=1, le=90)
    stock_safety_days: int = Field(default=3, ge=0, le=30)
    business_lookback_days: int = Field(default=90, ge=30, le=365)
    feedback_days: int = Field(default=365, ge=1, le=3650)
    external_risk_horizon_days: int = Field(default=30, ge=1, le=90)
    financial_anomaly_lookback_days: int = Field(default=365, ge=30, le=3650)
    max_inventory_items: int = Field(default=25, ge=1, le=100)

class AIInsightGenerate(BaseModel):
    prediction_type: PredictionType
    module_type: str | None = Field(default=None, max_length=100)
    entity_type: str | None = Field(default=None, max_length=100)
    entity_id: int | None = None
    title: str | None = Field(default=None, max_length=255)
    description: str | None = None
    period_start: date | None = None
    period_end: date | None = None
    forecast_period: str | None = Field(default=None, max_length=50)
    input_data: dict[str, Any] = Field(default_factory=dict)


class AIInsightRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    prediction_id: int
    business_id: int
    requested_by: int | None = None
    prediction_type: str
    module_type: str | None = None
    entity_type: str | None = None
    entity_id: int | None = None
    title: str | None = None
    description: str | None = None
    prediction_date: date
    period_start: date | None = None
    period_end: date | None = None
    forecast_period: str | None = None
    predicted_value: Decimal | None = None
    predicted_unit: str | None = None
    input_data: dict[str, Any] | None = None
    prediction_result: dict[str, Any]
    explanation: dict[str, Any] | None = None
    recommendations: dict[str, Any] | None = None
    confidence_score: Decimal | None = None
    risk_level: str | None = None
    model_name: str | None = None
    model_version: str | None = None
    algorithm: str | None = None
    model_metrics: dict[str, Any] | None = None
    status: str
    failure_reason: str | None = None
    is_active: bool
    generated_at: datetime
    expires_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class AIInsightListRead(BaseModel):
    items: list[AIInsightRead]
    total: int
    skip: int
    limit: int
