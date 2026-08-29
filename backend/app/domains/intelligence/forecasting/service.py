from datetime import date, timedelta
from decimal import Decimal
from sqlalchemy.orm import Session
from app.core.api_response import APIResponse
from app.models.ai_insight import AIInsight
from app.integrations.ml_client import MLClient
from .schema import SalesForecastRead

class AIForecastingService:
    def __init__(self): self.ml=MLClient()
    def forecast(self,db:Session,*,business_id:int,business_user_id:int,horizon_days:int=7,start_date=None):
        result=self.ml.sales_forecast(business_id=business_id,horizon_days=horizon_days,start_date=start_date.isoformat() if start_date else None)
        final=result['final_forecast']
        if not final.get('available'):
            return APIResponse(success=False,message='Forecast unavailable.',data=None,error=final.get('reason'))
        insight=AIInsight(
            business_id=business_id,requested_by=business_user_id,prediction_type='SALES_FORECAST',module_type='SALES',entity_type='BUSINESS',entity_id=business_id,
            title='AI Sales Forecast',description='SMEGROW multi-model sales revenue forecast.',prediction_date=date.today(),period_start=date.fromisoformat(result['forecast_start']),
            period_end=date.fromisoformat(result['forecast_start'])+timedelta(days=horizon_days-1),forecast_period=f'{horizon_days}_DAYS',
            predicted_value=Decimal(str(final['total_forecast'])),predicted_unit='LKR',input_data={'horizon_days':horizon_days,'subscription':result['subscription'],'readiness':result['readiness']},
            prediction_result=result,explanation={'models_used':final.get('models_used'),'weights':final.get('weights')},recommendations={'action':'Use the forecast as decision support and compare it with actual sales as new data arrives.'},
            confidence_score=Decimal(str(final.get('confidence',0.5))),risk_level=('HIGH' if final.get('confidence',0)<0.45 else 'MEDIUM' if final.get('confidence',0)<0.70 else 'LOW'),
            model_name='SMEGROW Multi-Model Forecast Ensemble',model_version='3.0',algorithm='DYNAMIC_WEIGHTED_ENSEMBLE',model_metrics={'models_used':final.get('models_used'),'weights':final.get('weights')},status='COMPLETED',is_active=True)
        db.add(insight); db.commit(); db.refresh(insight)
        return APIResponse(success=True,message='Sales forecast generated successfully.',data=SalesForecastRead(**result),error=None)
    def _raw(self, message: str, data):
        return APIResponse(success=True, message=message, data=data, error=None)

    def demand(self, *, business_id:int, horizon_days:int, start_date=None, inventory_id=None, max_items:int=25):
        return self._raw('Demand forecast generated successfully.', self.ml.demand_forecast(
            business_id=business_id, horizon_days=horizon_days,
            start_date=start_date.isoformat() if start_date else None, inventory_id=inventory_id, max_items=max_items))

    def stock(self, *, business_id:int, horizon_days:int, lead_time_days:int, safety_days:int, inventory_id=None, max_items:int=25):
        return self._raw('Stock recommendations generated successfully.', self.ml.stock_recommendation(
            business_id=business_id, horizon_days=horizon_days, lead_time_days=lead_time_days,
            safety_days=safety_days, inventory_id=inventory_id, max_items=max_items))

    def performance(self, *, business_id:int, lookback_days:int):
        return self._raw('Business performance analysis generated successfully.', self.ml.business_performance(
            business_id=business_id, lookback_days=lookback_days))

    def sentiment(self, *, business_id:int, days:int):
        return self._raw('Feedback sentiment analysis generated successfully.', self.ml.feedback_sentiment(
            business_id=business_id, days=days))

    def external_risk(self, *, start_date=None, horizon_days:int=30):
        return self._raw('External risk analysis generated successfully.', self.ml.external_risk(
            start_date=start_date.isoformat() if start_date else None, horizon_days=horizon_days))

    def financial_anomaly(self, *, business_id:int, lookback_days:int=365, max_results:int=20):
        return self._raw('Financial anomaly analysis generated successfully.', self.ml.financial_anomaly(
            business_id=business_id, lookback_days=lookback_days, max_results=max_results))

    def supplier_lead_time(self, *, business_id:int, supplier_id=None, inventory_id=None, history_days:int=1095, max_suppliers:int=25):
        return self._raw('Supplier lead-time prediction generated successfully.', self.ml.supplier_lead_time(
            business_id=business_id, supplier_id=supplier_id, inventory_id=inventory_id, history_days=history_days, max_suppliers=max_suppliers))

    def inventory_movement(self, *, business_id:int, lookback_days:int=365, inventory_id=None, max_items:int=100):
        return self._raw('Inventory movement intelligence generated successfully.', self.ml.inventory_movement(
            business_id=business_id, lookback_days=lookback_days, inventory_id=inventory_id, max_items=max_items))

    def dynamic_reorder(self, *, business_id:int, horizon_days:int=30, service_level:float=0.95, inventory_id=None, max_items:int=25):
        return self._raw('Dynamic reorder recommendations generated successfully.', self.ml.dynamic_reorder(
            business_id=business_id, horizon_days=horizon_days, service_level=service_level, inventory_id=inventory_id, max_items=max_items))

    def event_planning(self, *, business_id:int, horizon_days:int=60, reference_date=None, max_events:int=5, max_items:int=25, inventory_id=None):
        return self._raw('Upcoming event and seasonal planning generated successfully.', self.ml.event_aware_planning(
            business_id=business_id, horizon_days=horizon_days,
            reference_date=reference_date.isoformat() if reference_date else None,
            max_events=max_events, max_items=max_items, inventory_id=inventory_id))

service=AIForecastingService()
