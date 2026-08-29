from pathlib import Path
from ml.core.contracts import ModelSignal
from ml.core.features import business_baseline
from .config import MODEL_FILE
from .predictor import GlobalSalesPredictor

class GlobalSalesService:
    def predict(self, *, selected_daily, category, start_date, horizon_days, temporal_service):
        if not Path(MODEL_FILE).exists():
            return ModelSignal('MODEL_2',False,reason='Global Model 2 is not trained yet.').to_dict()
        baseline=business_baseline(selected_daily,28)
        if baseline<=0: return ModelSignal('MODEL_2',False,reason='Selected business has no usable revenue baseline.').to_dict()
        daily,md,metrics=GlobalSalesPredictor().predict(category=category,baseline_revenue=baseline,start_date=start_date,horizon_days=horizon_days,temporal_service=temporal_service)
        return ModelSignal('MODEL_2',True,daily,float(sum(x['predicted_revenue'] for x in daily)),float(md.get('quality',0.6)),float(md.get('quality',0.6)),algorithm=md.get('algorithm'),metrics=metrics,metadata={'category':category,'baseline_revenue':baseline}).to_dict()
