from __future__ import annotations
from datetime import datetime, timezone
import numpy as np
from sklearn.base import clone
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge, SGDRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from ml.core.artifacts import save_bundle, save_json
from ml.core.metrics import mae,rmse,wape,quality_from_wape
from ml.models.forecasting.m02_global_sales_baseline.loader import load_global_sales_from_manifest
from .config import *
from .features import prepare_global_demand

class GlobalDemandTrainer:
    def __init__(self, temporal_service): self.temporal_service=temporal_service

    def train_from_model2_manifest(self):
        df,sources=load_global_sales_from_manifest()
        md=self.train_dataframe(df)
        save_json(GLOBAL_SOURCES_FILE,{'sources':sources})
        return {**md,'sources':sources}

    def train_dataframe(self,df):
        frame,numeric=prepare_global_demand(df,self.temporal_service)
        if len(frame)<500: raise ValueError(f'Global demand dataset too small after preparation: {len(frame)} rows')
        categorical=['business_category']; features=categorical+numeric
        dates=sorted(frame['date'].dropna().unique()); cutoff=dates[max(0,min(len(dates)-2,int(len(dates)*0.80)-1))]
        train=frame[frame['date']<=cutoff].copy(); valid=frame[frame['date']>cutoff].copy()
        prep=ColumnTransformer([
            ('num',Pipeline([('imp',SimpleImputer(strategy='median')),('scale',StandardScaler())]),numeric),
            ('cat',Pipeline([('imp',SimpleImputer(strategy='most_frequent')),('onehot',OneHotEncoder(handle_unknown='ignore',sparse_output=False))]),categorical),
        ])
        candidates={
            'Ridge':Ridge(alpha=2.0),
            'SGDRegressor':SGDRegressor(loss='huber',alpha=0.0005,max_iter=1500,tol=1e-3,random_state=42),
        }
        st=train.sample(n=min(15000,len(train)),random_state=42) if len(train)>30000 else train
        sv=valid.sample(n=min(6000,len(valid)),random_state=42) if len(valid)>12000 else valid
        scored=[]
        for name,algo in candidates.items():
            pipe=Pipeline([('prep',clone(prep)),('model',algo)]); pipe.fit(st[features],st['demand_factor'])
            pred=np.clip(pipe.predict(sv[features]),0.05,5.0)
            m={'mae':mae(sv['demand_factor'],pred),'rmse':rmse(sv['demand_factor'],pred),'wape':wape(sv['demand_factor'],pred)}
            scored.append((m['wape'],name,algo,m))
        scored.sort(key=lambda x:x[0]); _,name,winner,selection_metrics=scored[0]
        best=Pipeline([('prep',clone(prep)),('model',clone(winner))]); best.fit(train[features],train['demand_factor'])
        pred=np.clip(best.predict(valid[features]),0.05,5.0)
        metrics={'mae':mae(valid['demand_factor'],pred),'rmse':rmse(valid['demand_factor'],pred),'wape':wape(valid['demand_factor'],pred),'selection_sample_metrics':selection_metrics}
        best.fit(frame[features],frame['demand_factor'])
        metadata={
            'model_name':MODEL_NAME,'model_version':MODEL_VERSION,'algorithm':name,
            'trained_at_utc':datetime.now(timezone.utc).isoformat(),'training_rows':int(len(frame)),
            'training_start':frame['date'].min().date().isoformat(),'training_data_until':frame['date'].max().date().isoformat(),
            'source_business_count':int(frame['source_business_id'].nunique()),
            'categories':sorted(frame['business_category'].dropna().unique().tolist()),'quality':quality_from_wape(metrics['wape']),
            'feature_columns':features,
        }
        save_bundle(GLOBAL_MODEL_FILE,{'model':best,'metadata':metadata,'metrics':metrics,'feature_columns':features,'numeric_features':numeric,'categorical_features':categorical})
        save_json(GLOBAL_METADATA_FILE,metadata); save_json(GLOBAL_METRICS_FILE,metrics)
        return {**metadata,'metrics':metrics}
