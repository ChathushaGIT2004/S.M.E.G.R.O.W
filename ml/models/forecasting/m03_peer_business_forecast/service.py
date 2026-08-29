from __future__ import annotations
from datetime import datetime, timezone
from pathlib import Path
import json, math, numpy as np, pandas as pd
from ml.core.artifacts import save_bundle,load_bundle,save_json
from ml.core.contracts import ModelSignal
from ml.core.features import business_baseline
from ml.core.retrain import should_retrain
from .config import *

class PeerBusinessService:
    def _paths(self,bid):
        d=ARTIFACT_DIR/f'business_{bid}'; return d/'peer_business_v1.joblib',d/'metadata.json'
    def _similarity(self, selected, peers, category):
        sb=max(business_baseline(selected,28),1.0); sa=max(float((selected['daily_revenue']>0).mean()),0.01); rows=[]
        for bid,g in peers.groupby('business_id'):
            pb=max(business_baseline(g,28),1.0); pa=max(float((g['daily_revenue']>0).mean()),0.01)
            scale=math.exp(-abs(math.log(pb/sb))); activity=max(0,1-abs(pa-sa)); rows.append((bid,0.7*scale+0.3*activity))
        return sorted(rows,key=lambda x:x[1],reverse=True)[:TOP_PEERS]
    def _train(self,business_id,selected,all_daily,category):
        peer=all_daily[all_daily['business_id']!=business_id].copy()
        if 'business_category' in peer: peer=peer[peer['business_category']==category]
        sims=self._similarity(selected,peer,category)
        if not sims: raise ValueError('No similar businesses with recent sales data.')
        selected_ids=[x[0] for x in sims]; sim_map=dict(sims); p=peer[peer['business_id'].isin(selected_ids)].copy(); p['date']=pd.to_datetime(p['date'])
        factors=[]; dow=[]
        for bid,g in p.groupby('business_id'):
            g=g.sort_values('date'); recent=g[g['date']>g['date'].max()-pd.Timedelta(days=14)]['daily_revenue'].mean(); prior=g[(g['date']<=g['date'].max()-pd.Timedelta(days=14)) & (g['date']>g['date'].max()-pd.Timedelta(days=42))]['daily_revenue'].mean()
            trend=float(recent/(prior+1e-6)) if prior>0 else 1.0; factors.append((trend,sim_map[bid]))
            base=max(float(g['daily_revenue'].mean()),1e-6); tmp=g.copy(); tmp['dow']=tmp['date'].dt.dayofweek
            for k,v in tmp.groupby('dow')['daily_revenue'].mean().items(): dow.append((int(k),float(v/base),sim_map[bid]))
        overall=sum(f*w for f,w in factors)/max(sum(w for _,w in factors),1e-6); overall=float(np.clip(overall,0.5,1.8))
        dow_f={}
        for k in range(7):
            z=[(f,w) for kk,f,w in dow if kk==k]; dow_f[str(k)]=float(np.clip(sum(f*w for f,w in z)/max(sum(w for _,w in z),1e-6),0.5,1.7)) if z else 1.0
        quality=float(min(0.9,0.45+0.05*len(sims)+0.35*np.mean([s for _,s in sims])))
        bundle={'overall_trend_factor':overall,'dow_factors':dow_f,'peers':[{'business_id':int(b),'similarity':round(float(s),4)} for b,s in sims],'quality':quality,
                'training_data_until':p['date'].max().date().isoformat(),'training_rows':int(len(p)),'trained_at_utc':datetime.now(timezone.utc).isoformat()}
        model_path,meta_path=self._paths(business_id); save_bundle(model_path,bundle); save_json(meta_path,{k:v for k,v in bundle.items() if k!='dow_factors'}); return bundle
    def predict(self,*,business_id,selected_daily,all_daily,category,start_date,horizon_days):
        if selected_daily.empty or all_daily.empty: return ModelSignal('MODEL_3',False,reason='Insufficient peer sales data.').to_dict()
        # attach category to all_daily when pipeline has mapping
        mp,mdp=self._paths(business_id); data_until=pd.to_datetime(all_daily['date']).max(); retrain,why=should_retrain(mdp,data_until=data_until,row_count=len(all_daily),max_age_days=14,min_new_days=7,min_new_rows_ratio=.10)
        try: bundle=self._train(business_id,selected_daily,all_daily,category) if retrain or not mp.exists() else load_bundle(mp)
        except Exception as e: return ModelSignal('MODEL_3',False,reason=str(e)).to_dict()
        baseline=business_baseline(selected_daily,28); start=pd.Timestamp(start_date); daily=[]
        for i in range(int(horizon_days)):
            dt=start+pd.Timedelta(days=i); factor=bundle['overall_trend_factor']*bundle['dow_factors'].get(str(dt.dayofweek),1.0); val=max(0,baseline*factor)
            daily.append({'date':dt.date().isoformat(),'predicted_revenue':round(val,2),'peer_factor':round(factor,4)})
        return ModelSignal('MODEL_3',True,daily,float(sum(x['predicted_revenue'] for x in daily)),bundle['quality'],bundle['quality'],algorithm='WEIGHTED_SIMILAR_BUSINESS_TREND',metadata={'peers':bundle['peers'],'retrain_reason':why}).to_dict()
