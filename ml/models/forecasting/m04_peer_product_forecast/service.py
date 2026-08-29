from __future__ import annotations
from datetime import datetime, timezone
import numpy as np, pandas as pd
from ml.core.artifacts import save_bundle,load_bundle,save_json
from ml.core.contracts import ModelSignal
from ml.core.features import normalize_item_name,business_baseline
from ml.core.retrain import should_retrain
from .config import *

class PeerProductService:
    def _paths(self,bid): d=ARTIFACT_DIR/f'business_{bid}'; return d/'peer_product_v1.joblib',d/'metadata.json'
    def _train(self,business_id,selected_lines,all_lines):
        s=selected_lines.copy(); p=all_lines[all_lines['business_id']!=business_id].copy()
        s['key']=s['item_name'].map(normalize_item_name); p['key']=p['item_name'].map(normalize_item_name)
        shares=s.groupby('key')['sales_revenue'].sum(); shares=shares[shares>0]; shares=shares/shares.sum() if shares.sum()>0 else shares
        matched=p[p['key'].isin(shares.index)].copy()
        if matched.empty: raise ValueError('No matching products found among peer businesses.')
        matched['date']=pd.to_datetime(matched['date']); factors={}
        for key,g in matched.groupby('key'):
            end=g['date'].max(); recent=g[g['date']>end-pd.Timedelta(days=14)]['quantity'].sum()/14; prior=g[(g['date']<=end-pd.Timedelta(days=14)) & (g['date']>end-pd.Timedelta(days=42))]['quantity'].sum()/28
            factors[key]=float(np.clip(recent/(prior+1e-6) if prior>0 else 1.0,0.5,1.8))
        used=[k for k in shares.index if k in factors]; weight=sum(float(shares.get(k,0)) for k in used)
        overall=sum(float(shares.get(k,0))*factors[k] for k in used)/max(weight,1e-6)
        quality=float(min(.9,.45+.05*len(used)+.3*min(1,weight)))
        bundle={'product_factors':factors,'overall_factor':float(overall),'matched_products':used,'quality':quality,'training_rows':int(len(matched)),
                'training_data_until':matched['date'].max().date().isoformat(),'trained_at_utc':datetime.now(timezone.utc).isoformat()}
        mp,mdp=self._paths(business_id); save_bundle(mp,bundle); save_json(mdp,{k:v for k,v in bundle.items() if k!='product_factors'}); return bundle
    def predict(self,*,business_id,selected_lines,selected_daily,all_lines,start_date,horizon_days):
        if selected_lines.empty or all_lines.empty: return ModelSignal('MODEL_4',False,reason='Insufficient product sales data.').to_dict()
        mp,mdp=self._paths(business_id); data_until=pd.to_datetime(all_lines['date']).max(); retrain,why=should_retrain(mdp,data_until=data_until,row_count=len(all_lines),max_age_days=14,min_new_days=7,min_new_rows_ratio=.10)
        try: bundle=self._train(business_id,selected_lines,all_lines) if retrain or not mp.exists() else load_bundle(mp)
        except Exception as e: return ModelSignal('MODEL_4',False,reason=str(e)).to_dict()
        baseline=business_baseline(selected_daily,28); start=pd.Timestamp(start_date); factor=float(bundle['overall_factor'])
        daily=[{'date':(start+pd.Timedelta(days=i)).date().isoformat(),'predicted_revenue':round(max(0,baseline*factor),2),'peer_product_factor':round(factor,4)} for i in range(int(horizon_days))]
        return ModelSignal('MODEL_4',True,daily,float(sum(x['predicted_revenue'] for x in daily)),bundle['quality'],bundle['quality'],algorithm='WEIGHTED_MATCHED_PRODUCT_TREND',metadata={'matched_products':bundle['matched_products'],'retrain_reason':why}).to_dict()
