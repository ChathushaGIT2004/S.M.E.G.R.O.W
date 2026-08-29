import sys
from pathlib import Path

BACKEND=Path(__file__).resolve().parent.parent
if str(BACKEND) not in sys.path: sys.path.insert(0,str(BACKEND))

from ml.models.forecasting.m01_temporal_context.service import TemporalEventService
from ml.models.forecasting.m02_global_sales_baseline.predictor import GlobalSalesPredictor
from ml.models.forecasting.m08_demand_forecast.predictor import GlobalDemandPredictor
from ml.models.risk.m13_external_risk.service import ExternalRiskService

print('='*60)
print('SMEGROW FULL ML OFFLINE SMOKE TEST')
print('='*60)

temporal=TemporalEventService()
print('Model 1:', temporal.get_model_info())

sales,md,_=GlobalSalesPredictor().predict(
    category='FOOD_GROCERIES',baseline_revenue=10000,start_date='2026-08-22',horizon_days=3,temporal_service=temporal
)
print('Model 2:',md['algorithm'],sales)

demand,dmd,_=GlobalDemandPredictor().predict(
    category='FOOD_GROCERIES',subcategory='UNKNOWN',baseline_quantity=10,start_date='2026-08-22',horizon_days=3,temporal_service=temporal
)
print('Global demand:',dmd['algorithm'],demand)

risk=ExternalRiskService().analyze(start_date='2026-08-21',horizon_days=30)
print('External risk:',risk['risk_level'],risk['event_count'],'known events')

print('OFFLINE ML ARTIFACT TEST PASSED')
