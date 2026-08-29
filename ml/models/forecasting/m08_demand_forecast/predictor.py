from __future__ import annotations
from pathlib import Path
import numpy as np
import pandas as pd
from ml.core.artifacts import load_bundle
from .config import GLOBAL_MODEL_FILE

class GlobalDemandPredictor:
    def __init__(self, model_path=GLOBAL_MODEL_FILE):
        self.model_path=Path(model_path); self.bundle=load_bundle(self.model_path)

    def predict(self, *, category, subcategory, baseline_quantity, start_date, horizon_days, temporal_service):
        dates=pd.date_range(pd.Timestamp(start_date).normalize(),periods=int(horizon_days),freq='D')
        ctx=temporal_service.get_context(dates.min(),dates.max()).copy()
        ctx['business_category']=category
        features=self.bundle['feature_columns']
        for c in features:
            if c not in ctx: ctx[c]=0
        factor=np.clip(self.bundle['model'].predict(ctx[features]),0.05,5.0)
        daily=[{'date':d.date().isoformat(),'predicted_quantity':round(float(baseline_quantity)*float(f),3),'pattern_factor':round(float(f),4)} for d,f in zip(dates,factor)]
        return daily,self.bundle['metadata'],self.bundle.get('metrics',{})
