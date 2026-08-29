from datetime import date
import pandas as pd

from ml.models.forecasting.m01_temporal_context.service import TemporalEventService
from ml.models.forecasting.m08_demand_forecast.predictor import GlobalDemandPredictor
from ml.models.recommendations.m09_stock_recommendation.service import StockRecommendationService
from ml.models.customer_intelligence.m10_feedback_sentiment.service import FeedbackSentimentService
from ml.models.risk.m13_external_risk.service import ExternalRiskService
from ml.core.subscription_policy import resolve_ai_features


def test_global_demand_artifact_predicts():
    temporal=TemporalEventService()
    daily,md,metrics=GlobalDemandPredictor().predict(
        category='FOOD_GROCERIES',
        subcategory='UNKNOWN',
        baseline_quantity=10,
        start_date='2026-08-22',
        horizon_days=3,
        temporal_service=temporal,
    )
    assert len(daily)==3
    assert all(x['predicted_quantity']>=0 for x in daily)
    assert md['model_name']=='SMEGROW Global Demand Pattern Model'


class FakeDemand:
    def forecast_business(self,db,**kwargs):
        return {'items':[{
            'available':True,
            'inventory':{'inventory_id':1,'name':'Rice','current_stock':5,'reorder_level':4,'cost_price':100},
            'total_quantity':30.0,'average_daily_quantity':3.0,'confidence':0.8,
        }]}
    def forecast_item(self,db,**kwargs):
        return self.forecast_business(db,**kwargs)['items'][0]


def test_stock_recommendation_consumes_demand():
    out=StockRecommendationService(demand_service=FakeDemand()).recommend(
        None,business_id=1,horizon_days=10,lead_time_days=5,safety_days=2,max_items=10
    )
    assert out['available'] is True
    assert out['recommendations'][0]['recommended_order_quantity']>0
    assert out['risk_level'] in {'LOW','MEDIUM','HIGH'}


class FakeFeedbackAdapter:
    def get_feedbacks(self,db,business_id,days=None):
        return pd.DataFrame([
            {'feedback_id':1,'rating':5,'comment':'Great quality and friendly service'},
            {'feedback_id':2,'rating':1,'comment':'Very slow and bad service'},
            {'feedback_id':3,'rating':4,'comment':'Good product'},
        ])


def test_feedback_fallback_or_model_returns_summary():
    out=FeedbackSentimentService(adapter=FakeFeedbackAdapter()).analyze_business(None,business_id=1)
    assert out['available'] is True
    assert out['feedback_count']==3
    assert 0<=out['sentiment_score']<=100


def test_external_risk_returns_verified_context():
    out=ExternalRiskService().analyze(start_date='2026-08-21',horizon_days=30)
    assert out['available'] is True
    assert out['risk_level'] in {'LOW','MEDIUM','HIGH'}
    assert 'knowledge_coverage_end' in out


def test_subscription_feature_sets():
    assert 'STOCK_RECOMMENDATION' not in resolve_ai_features('BASIC',{})
    assert 'STOCK_RECOMMENDATION' in resolve_ai_features('STANDARD',{})
