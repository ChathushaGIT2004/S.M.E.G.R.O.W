from ml.core.artifacts import save_bundle,load_bundle,save_json
from ml.core.contracts import ModelSignal
from ml.core.modeling import train_autoregressive,recursive_forecast
from ml.core.retrain import should_retrain
from .config import ARTIFACT_DIR,TRAIN_WINDOW_DAYS

class LocalShortTermService:
    def _paths(self,bid): d=ARTIFACT_DIR/f'business_{bid}'; return d/'local_short_term_v1.joblib',d/'metadata.json'
    def predict(self,*,business_id,daily,readiness,start_date,horizon_days,temporal_service):
        if not readiness.get('short_term_ready'): return ModelSignal('MODEL_6',False,reason='Business is not ready for short-term personalization.',metadata=readiness).to_dict()
        mp,mdp=self._paths(business_id); until=daily['date'].max(); retrain,why=should_retrain(mdp,data_until=until,row_count=len(daily),max_age_days=7,min_new_days=7,min_new_rows_ratio=.08)
        try:
            if retrain or not mp.exists():
                b=train_autoregressive(daily,temporal_service,recent_days=TRAIN_WINDOW_DAYS); save_bundle(mp,b); save_json(mdp,{k:v for k,v in b.items() if k not in {'model','history_tail'}})
            else: b=load_bundle(mp)
            fc=recursive_forecast(b,temporal_service,start_date,horizon_days); q=float(b.get('quality',.6))
            return ModelSignal('MODEL_6',True,fc,float(sum(x['predicted_revenue'] for x in fc)),q,q,algorithm=b.get('algorithm'),metrics=b.get('metrics',{}),metadata={'retrain_reason':why,'window_days':TRAIN_WINDOW_DAYS}).to_dict()
        except Exception as e: return ModelSignal('MODEL_6',False,reason=str(e)).to_dict()
