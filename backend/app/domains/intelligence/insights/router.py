from datetime import date

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.core.session import get_db
from app.core.business_context import business_context, request_meta

from app.domains.intelligence.insights.schema import (
    AIInsightGenerate,
    AIInsightListRead,
    AIInsightRead,
    AISalesForecastRequest,
    AIDemandForecastRequest,
    AIStockRecommendationRequest,
    AIBusinessPerformanceRequest,
    AIFeedbackSentimentRequest,
    AIExternalRiskRequest,
    AIFinancialAnomalyRequest,
    AISupplierLeadTimeRequest,
    AIInventoryMovementRequest,
    AIDynamicReorderRequest,
    AIEventAwarePlanningRequest,
    AIFullMLRequest,
)
from app.domains.intelligence.insights.service import service


router = APIRouter(prefix="/ai-insights", tags=["AI Insights"])


def context(request: Request):
    business_id, business_user_id, _ = business_context(request)
    ip_address, device_info = request_meta(request)
    return business_id, business_user_id, ip_address, device_info


@router.post(
    "/generate-sales-forecast",
    response_model=APIResponse[AIInsightRead],
)
def generate_sales_forecast(
    payload: AISalesForecastRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, business_user_id, ip_address, device_info = context(request)
    return service.generate_sales_forecast(
        db,
        business_id=business_id,
        business_user_id=business_user_id,
        horizon_days=payload.horizon_days,
        start_date=payload.start_date,
        ip_address=ip_address,
        device_info=device_info,
    )


@router.get(
    "/sales-forecast/latest",
    response_model=APIResponse[AIInsightRead],
)
def latest_sales_forecast(
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, _, _, _ = context(request)
    return service.latest_sales_forecast(
        db,
        business_id=business_id,
    )




@router.post(
    "/generate-demand-forecast",
    response_model=APIResponse[AIInsightRead],
)
def generate_demand_forecast(
    payload: AIDemandForecastRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, business_user_id, ip_address, device_info = context(request)
    return service.generate_demand_forecast(
        db,
        business_id=business_id,
        business_user_id=business_user_id,
        horizon_days=payload.horizon_days,
        start_date=payload.start_date,
        inventory_id=payload.inventory_id,
        max_items=payload.max_items,
        ip_address=ip_address,
        device_info=device_info,
    )


@router.post(
    "/generate-stock-recommendation",
    response_model=APIResponse[AIInsightRead],
)
def generate_stock_recommendation(
    payload: AIStockRecommendationRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, business_user_id, ip_address, device_info = context(request)
    return service.generate_stock_recommendation(
        db,
        business_id=business_id,
        business_user_id=business_user_id,
        horizon_days=payload.horizon_days,
        lead_time_days=payload.lead_time_days,
        safety_days=payload.safety_days,
        inventory_id=payload.inventory_id,
        max_items=payload.max_items,
        ip_address=ip_address,
        device_info=device_info,
    )


@router.post(
    "/generate-business-performance",
    response_model=APIResponse[AIInsightRead],
)
def generate_business_performance(
    payload: AIBusinessPerformanceRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, business_user_id, ip_address, device_info = context(request)
    return service.generate_business_performance(
        db,
        business_id=business_id,
        business_user_id=business_user_id,
        lookback_days=payload.lookback_days,
        ip_address=ip_address,
        device_info=device_info,
    )


@router.post(
    "/generate-feedback-sentiment",
    response_model=APIResponse[AIInsightRead],
)
def generate_feedback_sentiment(
    payload: AIFeedbackSentimentRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, business_user_id, ip_address, device_info = context(request)
    return service.generate_feedback_sentiment(
        db,
        business_id=business_id,
        business_user_id=business_user_id,
        days=payload.days,
        ip_address=ip_address,
        device_info=device_info,
    )


@router.post(
    "/generate-external-risk",
    response_model=APIResponse[AIInsightRead],
)
def generate_external_risk(
    payload: AIExternalRiskRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, business_user_id, ip_address, device_info = context(request)
    return service.generate_external_risk(
        db,
        business_id=business_id,
        business_user_id=business_user_id,
        start_date=payload.start_date,
        horizon_days=payload.horizon_days,
        ip_address=ip_address,
        device_info=device_info,
    )


@router.post(
    "/generate-financial-anomaly",
    response_model=APIResponse[AIInsightRead],
)
def generate_financial_anomaly(
    payload: AIFinancialAnomalyRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, business_user_id, ip_address, device_info = context(request)
    return service.generate_financial_anomaly(
        db,
        business_id=business_id,
        business_user_id=business_user_id,
        lookback_days=payload.lookback_days,
        max_results=payload.max_results,
        ip_address=ip_address,
        device_info=device_info,
    )


@router.post(
    "/generate-supplier-lead-time",
    response_model=APIResponse[AIInsightRead],
)
def generate_supplier_lead_time(
    payload: AISupplierLeadTimeRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, business_user_id, ip_address, device_info = context(request)
    return service.generate_supplier_lead_time(
        db, business_id=business_id, business_user_id=business_user_id,
        supplier_id=payload.supplier_id, inventory_id=payload.inventory_id,
        history_days=payload.history_days, max_suppliers=payload.max_suppliers,
        ip_address=ip_address, device_info=device_info,
    )


@router.post(
    "/generate-inventory-movement",
    response_model=APIResponse[AIInsightRead],
)
def generate_inventory_movement(
    payload: AIInventoryMovementRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, business_user_id, ip_address, device_info = context(request)
    return service.generate_inventory_movement(
        db, business_id=business_id, business_user_id=business_user_id,
        lookback_days=payload.lookback_days, inventory_id=payload.inventory_id, max_items=payload.max_items,
        ip_address=ip_address, device_info=device_info,
    )


@router.post(
    "/generate-dynamic-reorder",
    response_model=APIResponse[AIInsightRead],
)
def generate_dynamic_reorder(
    payload: AIDynamicReorderRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, business_user_id, ip_address, device_info = context(request)
    return service.generate_dynamic_reorder(
        db, business_id=business_id, business_user_id=business_user_id,
        horizon_days=payload.horizon_days, service_level=payload.service_level,
        inventory_id=payload.inventory_id, max_items=payload.max_items,
        ip_address=ip_address, device_info=device_info,
    )


@router.post(
    "/generate-event-planning",
    response_model=APIResponse[AIInsightRead],
)
def generate_event_aware_planning(
    payload: AIEventAwarePlanningRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, business_user_id, ip_address, device_info = context(request)
    return service.generate_event_aware_planning(
        db,
        business_id=business_id,
        business_user_id=business_user_id,
        horizon_days=payload.horizon_days,
        reference_date=payload.reference_date,
        max_events=payload.max_events,
        max_items=payload.max_items,
        inventory_id=payload.inventory_id,
        ip_address=ip_address,
        device_info=device_info,
    )


@router.post(
    "/generate-all",
    response_model=APIResponse[AIInsightRead],
)
def generate_all_ml_insights(
    payload: AIFullMLRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, business_user_id, ip_address, device_info = context(request)
    return service.generate_full_ml_review(
        db,
        business_id=business_id,
        business_user_id=business_user_id,
        sales_horizon_days=payload.sales_horizon_days,
        demand_horizon_days=payload.demand_horizon_days,
        stock_lead_time_days=payload.stock_lead_time_days,
        stock_safety_days=payload.stock_safety_days,
        business_lookback_days=payload.business_lookback_days,
        feedback_days=payload.feedback_days,
        external_risk_horizon_days=payload.external_risk_horizon_days,
        financial_anomaly_lookback_days=payload.financial_anomaly_lookback_days,
        max_inventory_items=payload.max_inventory_items,
        ip_address=ip_address,
        device_info=device_info,
    )


@router.post(
    "/generate-business-review",
    response_model=APIResponse[AIInsightRead],
)
def generate_business_review(
    request: Request,
    from_date: date | None = None,
    to_date: date | None = None,
    db: Session = Depends(get_db),
):
    business_id, business_user_id, ip_address, device_info = context(request)
    return service.generate_business_review(
        db,
        business_id=business_id,
        business_user_id=business_user_id,
        from_date=from_date,
        to_date=to_date,
        ip_address=ip_address,
        device_info=device_info,
    )


@router.post(
    "/generate",
    response_model=APIResponse[AIInsightRead],
)
def generate_insight(
    payload: AIInsightGenerate,
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, business_user_id, ip_address, device_info = context(request)
    return service.generate(
        db,
        payload=payload,
        business_id=business_id,
        business_user_id=business_user_id,
        ip_address=ip_address,
        device_info=device_info,
    )


@router.get("/system-status")
def system_status(
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, _, _, _ = context(request)
    return service.system_status(db, business_id=business_id)


@router.get("", response_model=APIResponse[AIInsightListRead])
def list_insights(
    request: Request,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    prediction_type: str | None = None,
    is_active: bool | None = True,
    db: Session = Depends(get_db),
):
    business_id, _, _, _ = context(request)
    return service.list(
        db,
        business_id=business_id,
        skip=skip,
        limit=limit,
        prediction_type=prediction_type,
        is_active=is_active,
    )


@router.get(
    "/latest/{prediction_type}",
    response_model=APIResponse[AIInsightRead],
)
def latest_insight_by_type(
    prediction_type: str,
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, _, _, _ = context(request)
    return service.latest_by_type(
        db, business_id=business_id, prediction_type=prediction_type
    )


@router.get("/{prediction_id}", response_model=APIResponse[AIInsightRead])
def get_insight(
    prediction_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, _, _, _ = context(request)
    return service.get(
        db,
        prediction_id=prediction_id,
        business_id=business_id,
    )


@router.delete("/{prediction_id}", response_model=APIResponse[None])
def archive_insight(
    prediction_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, business_user_id, ip_address, device_info = context(request)
    return service.archive(
        db,
        prediction_id=prediction_id,
        business_id=business_id,
        business_user_id=business_user_id,
        ip_address=ip_address,
        device_info=device_info,
    )
