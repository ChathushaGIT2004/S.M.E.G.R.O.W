from __future__ import annotations
from datetime import date
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from ml.pipelines.sales_forecast_pipeline import SalesForecastPipeline
from ml.models.forecasting.m08_demand_forecast.service import DemandForecastService
from ml.models.recommendations.m09_stock_recommendation.service import StockRecommendationService
from ml.models.business_intelligence.m12_business_performance.service import BusinessPerformanceService
from ml.models.customer_intelligence.m10_feedback_sentiment.service import FeedbackSentimentService
from ml.models.risk.m13_external_risk.service import ExternalRiskService
from ml.models.risk.m15_financial_anomaly.service import FinancialAnomalyService
from ml.models.finance.m14_expense_classification.service import ExpenseClassificationService
from ml.models.supply_chain.m16_supplier_lead_time.service import SupplierLeadTimeService
from ml.models.recommendations.m17_dynamic_reorder.service import DynamicReorderService
from ml.models.business_intelligence.m18_inventory_movement.service import InventoryMovementService
from ml.models.recommendations.event_aware_planning.service import EventAwarePlanningService

router=APIRouter()
sales=SalesForecastPipeline(); demand=DemandForecastService(); stock=StockRecommendationService(demand_service=demand)
performance=BusinessPerformanceService(); sentiment=FeedbackSentimentService(); risk=ExternalRiskService(); expense_classifier=ExpenseClassificationService(); financial_anomaly=FinancialAnomalyService(); supplier_lead=SupplierLeadTimeService(); inventory_movement=InventoryMovementService(); dynamic_reorder=DynamicReorderService(lead_time_service=supplier_lead, movement_service=inventory_movement); event_planning=EventAwarePlanningService(demand_service=demand, reorder_service=dynamic_reorder)

class SalesReq(BaseModel):
    business_id:int; horizon_days:int=Field(default=7,ge=1,le=90); start_date:date|None=None
class DemandReq(BaseModel):
    business_id:int; horizon_days:int=Field(default=14,ge=1,le=90); start_date:date|None=None; inventory_id:int|None=None; max_items:int=25
class StockReq(BaseModel):
    business_id:int; horizon_days:int=14; lead_time_days:int=7; safety_days:int=3; inventory_id:int|None=None; max_items:int=25
class PerfReq(BaseModel): business_id:int; lookback_days:int=90
class SentReq(BaseModel): business_id:int; days:int=365
class RiskReq(BaseModel): start_date:date|None=None; horizon_days:int=30
class FinancialAnomalyReq(BaseModel):
    business_id:int
    lookback_days:int=Field(default=365,ge=30,le=3650)
    max_results:int=Field(default=20,ge=1,le=100)


class SupplierLeadTimeReq(BaseModel):
    business_id:int
    supplier_id:int|None=None
    inventory_id:int|None=None
    history_days:int=Field(default=1095,ge=30,le=3650)
    max_suppliers:int=Field(default=25,ge=1,le=100)

class InventoryMovementReq(BaseModel):
    business_id:int
    lookback_days:int=Field(default=365,ge=30,le=3650)
    inventory_id:int|None=None
    max_items:int=Field(default=100,ge=1,le=500)

class DynamicReorderReq(BaseModel):
    business_id:int
    horizon_days:int=Field(default=30,ge=1,le=90)
    service_level:float=Field(default=0.95,ge=0.80,le=0.999)
    inventory_id:int|None=None
    max_items:int=Field(default=25,ge=1,le=200)

class EventAwarePlanningReq(BaseModel):
    business_id:int
    horizon_days:int=Field(default=60,ge=7,le=120)
    reference_date:date|None=None
    max_events:int=Field(default=5,ge=1,le=12)
    max_items:int=Field(default=25,ge=1,le=200)
    inventory_id:int|None=None

class ExpenseClassifyReq(BaseModel):
    description:str=Field(min_length=2,max_length=1000)
    amount:float|None=Field(default=None,ge=0)
    business_category:str|None=None

def run(fn):
    try: return fn()
    except ValueError as e: raise HTTPException(status_code=400,detail=str(e)) from e

@router.post("/forecast/sales")
def forecast_sales(q:SalesReq): return run(lambda:sales.run(None,**q.model_dump()))
@router.post("/forecast/demand")
def forecast_demand(q:DemandReq):
    d=q.model_dump()
    if d.pop("inventory_id") is not None:
        inv=q.inventory_id
        return run(lambda:demand.forecast_item(None,inventory_id=inv,**d))
    return run(lambda:demand.forecast_business(None,**d))
@router.post("/recommendations/stock")
def recommend_stock(q:StockReq): return run(lambda:stock.recommend(None,**q.model_dump()))
@router.post("/analysis/business-performance")
def business_performance(q:PerfReq): return run(lambda:performance.analyze(None,**q.model_dump()))
@router.post("/analysis/feedback-sentiment")
def feedback_sentiment(q:SentReq): return run(lambda:sentiment.analyze_business(None,**q.model_dump()))
@router.post("/analysis/external-risk")
def external_risk(q:RiskReq): return run(lambda:risk.analyze(**q.model_dump()))

@router.post("/analysis/expense-classification")
def expense_classification(q:ExpenseClassifyReq):
    return run(lambda:expense_classifier.classify(**q.model_dump()))

@router.post("/analysis/financial-anomaly")
def financial_anomaly_detection(q:FinancialAnomalyReq):
    return run(lambda:financial_anomaly.analyze(None,**q.model_dump()))

@router.post("/analysis/supplier-lead-time")
def supplier_lead_time(q:SupplierLeadTimeReq):
    return run(lambda:supplier_lead.predict_business(None,**q.model_dump()))

@router.post("/analysis/inventory-movement")
def inventory_movement_analysis(q:InventoryMovementReq):
    return run(lambda:inventory_movement.analyze(None,**q.model_dump()))

@router.post("/recommendations/dynamic-reorder")
def dynamic_reorder_recommendation(q:DynamicReorderReq):
    return run(lambda:dynamic_reorder.recommend(None,**q.model_dump()))
@router.post("/analysis/event-aware-planning")
def event_aware_planning(q:EventAwarePlanningReq):
    return run(lambda:event_planning.plan(None,**q.model_dump()))

