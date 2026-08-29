from typing import Any
from fastapi import APIRouter, Depends, Request, HTTPException
from sqlalchemy.orm import Session
from app.core.api_response import APIResponse
from app.core.session import get_db
from app.domains.intelligence.forecasting.schema import (
    SalesForecastRequest, SalesForecastRead, DemandForecastRequest, StockRecommendationRequest,
    BusinessPerformanceRequest, FeedbackSentimentRequest, ExternalRiskRequest, FinancialAnomalyRequest,
    SupplierLeadTimeRequest, InventoryMovementRequest, DynamicReorderRequest, EventAwarePlanningRequest,
)
from app.domains.intelligence.forecasting.service import service

router=APIRouter(prefix='/ai-forecasting',tags=['AI Forecasting'])

def context(request:Request):
    bu=getattr(request.state,'business_user',None)
    if bu is None: raise HTTPException(status_code=403,detail='Active business context required.')
    return bu.business_id,bu.business_user_id

@router.post('/sales',response_model=APIResponse[SalesForecastRead])
def sales_forecast(payload:SalesForecastRequest,request:Request,db:Session=Depends(get_db)):
    b,u=context(request); return service.forecast(db,business_id=b,business_user_id=u,horizon_days=payload.horizon_days,start_date=payload.start_date)

@router.post('/demand', response_model=APIResponse[dict[str,Any]])
def demand_forecast(payload:DemandForecastRequest, request:Request):
    b,_=context(request); return service.demand(business_id=b, **payload.model_dump())

@router.post('/stock', response_model=APIResponse[dict[str,Any]])
def stock_recommendation(payload:StockRecommendationRequest, request:Request):
    b,_=context(request); return service.stock(business_id=b, **payload.model_dump())

@router.post('/business-performance', response_model=APIResponse[dict[str,Any]])
def business_performance(payload:BusinessPerformanceRequest, request:Request):
    b,_=context(request); return service.performance(business_id=b, **payload.model_dump())

@router.post('/feedback-sentiment', response_model=APIResponse[dict[str,Any]])
def feedback_sentiment(payload:FeedbackSentimentRequest, request:Request):
    b,_=context(request); return service.sentiment(business_id=b, **payload.model_dump())

@router.post('/external-risk', response_model=APIResponse[dict[str,Any]])
def external_risk(payload:ExternalRiskRequest, request:Request):
    context(request); return service.external_risk(**payload.model_dump())


@router.post('/financial-anomaly', response_model=APIResponse[dict[str,Any]])
def financial_anomaly(payload:FinancialAnomalyRequest, request:Request):
    b,_=context(request); return service.financial_anomaly(business_id=b, **payload.model_dump())


@router.post('/supplier-lead-time', response_model=APIResponse[dict[str,Any]])
def supplier_lead_time(payload:SupplierLeadTimeRequest, request:Request):
    b,_=context(request); return service.supplier_lead_time(business_id=b, **payload.model_dump())

@router.post('/inventory-movement', response_model=APIResponse[dict[str,Any]])
def inventory_movement(payload:InventoryMovementRequest, request:Request):
    b,_=context(request); return service.inventory_movement(business_id=b, **payload.model_dump())

@router.post('/dynamic-reorder', response_model=APIResponse[dict[str,Any]])
def dynamic_reorder(payload:DynamicReorderRequest, request:Request):
    b,_=context(request); return service.dynamic_reorder(business_id=b, **payload.model_dump())


@router.post('/event-planning', response_model=APIResponse[dict[str,Any]])
def event_planning(payload:EventAwarePlanningRequest, request:Request):
    b,_=context(request); return service.event_planning(business_id=b, **payload.model_dump())
