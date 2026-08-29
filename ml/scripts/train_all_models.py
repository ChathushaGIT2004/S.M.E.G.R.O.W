import sys
from pathlib import Path

BACKEND=Path(__file__).resolve().parent.parent
if str(BACKEND) not in sys.path: sys.path.insert(0,str(BACKEND))

from ml.models.forecasting.m01_temporal_context.trainer import TemporalEventTrainer
from ml.models.forecasting.m01_temporal_context.service import TemporalEventService
from ml.models.forecasting.m02_global_sales_baseline.loader import load_global_sales_from_manifest
from ml.models.forecasting.m02_global_sales_baseline.trainer import GlobalSalesTrainer
from ml.models.forecasting.m02_global_sales_baseline.config import TRAINING_SOURCES_FILE
from ml.core.artifacts import save_json
from ml.models.forecasting.m08_demand_forecast.trainer import GlobalDemandTrainer
from ml.models.customer_intelligence.m10_feedback_sentiment.trainer import FeedbackSentimentTrainer


def run(name,fn,optional=False):
    print('\n'+'='*60); print(name); print('='*60)
    try:
        result=fn(); print('SUCCESS'); print(result); return True
    except Exception as exc:
        print(('SKIPPED' if optional else 'FAILED')+f': {exc}')
        if not optional: raise
        return False

if __name__=='__main__':
    run('MODEL 1 - TEMPORAL EVENT',lambda:TemporalEventTrainer().train())
    temporal=TemporalEventService()
    def train_sales():
        df,sources=load_global_sales_from_manifest(); md=GlobalSalesTrainer(temporal).train_dataframe(df); save_json(TRAINING_SOURCES_FILE,{'sources':sources}); return {**md,'sources':sources}
    run('MODEL 2 - GLOBAL SALES',train_sales)
    run('GLOBAL DEMAND PATTERN',lambda:GlobalDemandTrainer(temporal).train_from_model2_manifest())
    run('FEEDBACK SENTIMENT',lambda:FeedbackSentimentTrainer().train_from_manifest(),optional=True)
    print('\nManual ML training complete. Models 3-6/local demand/business anomaly models train automatically from PostgreSQL when needed.')
