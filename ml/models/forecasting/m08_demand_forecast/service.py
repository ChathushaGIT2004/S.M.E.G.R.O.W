from __future__ import annotations
from datetime import date,timedelta
from pathlib import Path
import math
import pandas as pd

from ml.core.artifacts import load_bundle, save_bundle, save_json
from ml.core.retrain import should_retrain
from ml.core.time_series import train_autoregressive_target, recursive_forecast_target, fill_daily_target
from ml.models.forecasting.m01_temporal_context.service import TemporalEventService
from .config import *
from .predictor import GlobalDemandPredictor

class DemandForecastService:
    def __init__(self, adapter=None, temporal_service=None):
        if adapter is None:
            from ml.core.backend_client import SMEGROWDataAdapter
            adapter=SMEGROWDataAdapter()
        self.adapter=adapter; self.temporal=temporal_service or TemporalEventService()

    def _local_paths(self,business_id,inventory_id):
        d=ARTIFACT_DIR/f'business_{business_id}'; d.mkdir(parents=True,exist_ok=True)
        return d/f'inventory_{inventory_id}.joblib', d/f'inventory_{inventory_id}_metadata.json'

    def _readiness(self,daily):
        if daily is None or daily.empty:
            return {'ready':False,'history_days':0,'active_days':0,'reason':'No product sales history.'}
        x=daily.copy(); x['date']=pd.to_datetime(x['date']); hist=int((x['date'].max()-x['date'].min()).days+1)
        active=int((pd.to_numeric(x['daily_quantity'],errors='coerce').fillna(0)>0).sum())
        ready=hist>=90 and active>=30
        return {'ready':ready,'history_days':hist,'active_days':active,'reason':'Ready.' if ready else 'At least 90 history days and 30 active demand days are required for a local product model.'}

    def _baseline(self,daily,days=28):
        if daily is None or daily.empty: return 0.0
        d=fill_daily_target(daily,'daily_quantity'); vals=d['daily_quantity'].tail(days); positive=vals[vals>0]
        return float(positive.median() if len(positive) else vals.mean())

    def _local_signal(self,daily,business_id,inventory_id,start_date,horizon_days):
        readiness=self._readiness(daily)
        if not readiness['ready']:
            return {'available':False,'reason':readiness['reason'],'readiness':readiness}
        model_path,meta_path=self._local_paths(business_id,inventory_id)
        latest=pd.to_datetime(daily['date']).max().date()
        retrain,retrain_reason=should_retrain(meta_path,data_until=latest,row_count=len(daily),max_age_days=30,min_new_days=14,min_new_rows_ratio=0.15)
        if retrain:
            bundle=train_autoregressive_target(daily,'daily_quantity',self.temporal,prefix='quantity',recent_days=365)
            bundle['model_name']='SMEGROW Local Product Demand Model'; bundle['model_version']=LOCAL_MODEL_VERSION
            save_bundle(model_path,bundle)
            save_json(meta_path,{k:v for k,v in bundle.items() if k not in {'model','history_tail','feature_columns'}})
        bundle=load_bundle(model_path)
        daily_forecast=recursive_forecast_target(bundle,self.temporal,start_date,horizon_days,output_key='predicted_quantity')
        return {'available':True,'daily_forecast':daily_forecast,'total_quantity':round(sum(x['predicted_quantity'] for x in daily_forecast),3),
                'confidence':float(bundle.get('quality',0.5)),'quality':float(bundle.get('quality',0.5)),
                'algorithm':bundle.get('algorithm'),'metrics':bundle.get('metrics',{}),'readiness':readiness,'retrained':bool(retrain),'retrain_reason':retrain_reason}

    def forecast_item(self,db,*,business_id,inventory_id,horizon_days=14,start_date=None):
        start=start_date or (date.today()+timedelta(days=1))
        profile=self.adapter.get_business_profile(db,business_id)
        invs=self.adapter.get_inventory_items(db,business_id)
        row=invs[invs['inventory_id']==int(inventory_id)] if not invs.empty else pd.DataFrame()
        if row.empty:
            raise ValueError(f'Inventory {inventory_id} not found for business {business_id}.')
        inv=row.iloc[0].to_dict(); daily=self.adapter.get_product_daily_demand(db,business_id,int(inventory_id))
        baseline=self._baseline(daily)
        global_signal={'available':False,'reason':'Global demand model is not trained.'}
        if Path(GLOBAL_MODEL_FILE).exists() and baseline>0:
            pred=GlobalDemandPredictor()
            g,md,metrics=pred.predict(category=profile['business_category'],subcategory='UNKNOWN',baseline_quantity=baseline,start_date=start,horizon_days=horizon_days,temporal_service=self.temporal)
            global_signal={'available':True,'daily_forecast':g,'total_quantity':round(sum(x['predicted_quantity'] for x in g),3),
                           'confidence':float(md.get('quality',0.55)),'quality':float(md.get('quality',0.55)),'algorithm':md.get('algorithm'),'metrics':metrics}
        local_signal=self._local_signal(daily,business_id,int(inventory_id),start,horizon_days)
        signals=[]; weights={}
        if global_signal.get('available'): signals.append(('GLOBAL',global_signal,0.4))
        if local_signal.get('available'): signals.append(('LOCAL',local_signal,0.6))
        if not signals:
            return {'available':False,'inventory':inv,'reason':'No usable global or local demand signal.','global_signal':global_signal,'local_signal':local_signal}
        total_weight=sum(w for _,_,w in signals); weights={k:round(w/total_weight,4) for k,_,w in signals}
        dates=[]
        for i in range(horizon_days):
            dt=(pd.Timestamp(start)+pd.Timedelta(days=i)).date().isoformat(); value=0.0
            for key,sig,_ in signals:
                d={x['date']:x['predicted_quantity'] for x in sig['daily_forecast']}; value+=weights[key]*float(d.get(dt,0.0))
            dates.append({'date':dt,'predicted_quantity':round(value,3)})
        total=round(sum(x['predicted_quantity'] for x in dates),3)
        confidence=sum(weights[k]*float(sig.get('confidence',0.5)) for k,sig,_ in signals)
        return {'available':True,'inventory':inv,'category':profile['business_category'],'horizon_days':int(horizon_days),
                'forecast_start':pd.Timestamp(start).date().isoformat(),'daily_forecast':dates,'total_quantity':total,
                'average_daily_quantity':round(total/max(horizon_days,1),3),'confidence':round(confidence,4),'weights':weights,
                'global_signal':global_signal,'local_signal':local_signal,'model_name':'SMEGROW Hybrid Product Demand Forecast','model_version':'1.0'}

    def forecast_business(self,db,*,business_id,horizon_days=14,start_date=None,max_items=25):
        invs=self.adapter.get_inventory_items(db,business_id)
        if invs.empty:
            return {'available':False,'reason':'No active inventory items.','items':[]}
        lines=self.adapter.get_business_sales_lines(db,business_id,days=180)
        if lines is not None and not lines.empty:
            ranked=(lines.dropna(subset=['inventory_id']).groupby('inventory_id')['quantity'].sum().sort_values(ascending=False).index.tolist())
        else: ranked=[]
        remaining=[int(x) for x in invs['inventory_id'].tolist() if int(x) not in {int(r) for r in ranked}]
        ids=[int(x) for x in ranked]+remaining; ids=ids[:int(max_items)]
        items=[]
        for inventory_id in ids:
            try:
                items.append(self.forecast_item(db,business_id=business_id,inventory_id=inventory_id,horizon_days=horizon_days,start_date=start_date))
            except Exception as exc:
                items.append({'available':False,'inventory_id':inventory_id,'reason':str(exc)})
        available=[x for x in items if x.get('available')]
        total=sum(float(x.get('total_quantity') or 0) for x in available)
        confidence=sum(float(x.get('confidence',0)) for x in available)/len(available) if available else 0.0
        return {'available':bool(available),'business_id':business_id,'horizon_days':int(horizon_days),'items':items,
                'available_item_count':len(available),'total_predicted_units':round(total,3),'confidence':round(confidence,4),
                'model_name':'SMEGROW Business Demand Forecast','model_version':'1.0'}
