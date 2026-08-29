from datetime import date
from typing import Any
from pydantic import BaseModel, Field

class SalesForecastRequest(BaseModel):
    horizon_days:int=Field(default=7,ge=1,le=90)
    start_date:date|None=None

class SalesForecastRead(BaseModel):
    business:dict[str,Any]
    subscription:dict[str,Any]
    readiness:dict[str,Any]
    forecast_start:str
    horizon_days:int
    model_signals:list[dict[str,Any]]
    final_forecast:dict[str,Any]

class DemandForecastRequest(BaseModel):
    horizon_days:int=Field(default=14,ge=1,le=90)
    start_date:date|None=None
    inventory_id:int|None=None
    max_items:int=Field(default=25,ge=1,le=200)

class StockRecommendationRequest(BaseModel):
    horizon_days:int=Field(default=14,ge=1,le=90)
    lead_time_days:int=Field(default=7,ge=0,le=90)
    safety_days:int=Field(default=3,ge=0,le=90)
    inventory_id:int|None=None
    max_items:int=Field(default=25,ge=1,le=200)

class BusinessPerformanceRequest(BaseModel):
    lookback_days:int=Field(default=90,ge=7,le=730)

class FeedbackSentimentRequest(BaseModel):
    days:int=Field(default=365,ge=1,le=3650)

class ExternalRiskRequest(BaseModel):
    start_date:date|None=None
    horizon_days:int=Field(default=30,ge=1,le=365)


class FinancialAnomalyRequest(BaseModel):
    lookback_days:int=Field(default=365,ge=30,le=3650)
    max_results:int=Field(default=20,ge=1,le=100)


class SupplierLeadTimeRequest(BaseModel):
    supplier_id:int|None=None
    inventory_id:int|None=None
    history_days:int=Field(default=1095,ge=30,le=3650)
    max_suppliers:int=Field(default=25,ge=1,le=100)

class InventoryMovementRequest(BaseModel):
    lookback_days:int=Field(default=365,ge=30,le=3650)
    inventory_id:int|None=None
    max_items:int=Field(default=100,ge=1,le=500)

class DynamicReorderRequest(BaseModel):
    horizon_days:int=Field(default=30,ge=1,le=90)
    service_level:float=Field(default=0.95,ge=0.80,le=0.999)
    inventory_id:int|None=None
    max_items:int=Field(default=25,ge=1,le=200)


class EventAwarePlanningRequest(BaseModel):
    horizon_days:int=Field(default=60,ge=7,le=120)
    reference_date:date|None=None
    max_events:int=Field(default=5,ge=1,le=12)
    max_items:int=Field(default=25,ge=1,le=200)
    inventory_id:int|None=None
