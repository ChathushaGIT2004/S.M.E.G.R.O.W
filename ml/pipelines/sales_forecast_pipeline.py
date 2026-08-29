from __future__ import annotations
from datetime import date, timedelta
import pandas as pd
from ml.core.backend_client import SMEGROWDataAdapter
from ml.core.features import aggregate_daily_sales,fill_daily_gaps
from ml.core.readiness import assess_business_readiness
from ml.core.subscription_policy import resolve_capabilities
from ml.models.forecasting.m01_temporal_context.service import TemporalEventService
from ml.models.forecasting.m02_global_sales_baseline.service import GlobalSalesService
from ml.models.forecasting.m03_peer_business_forecast.service import PeerBusinessService
from ml.models.forecasting.m04_peer_product_forecast.service import PeerProductService
from ml.models.forecasting.m05_business_long_term_forecast.service import LocalLongTermService
from ml.models.forecasting.m06_business_short_term_forecast.service import LocalShortTermService
from ml.models.forecasting.m07_sales_ensemble.service import EnsembleService

class SalesForecastPipeline:
    def __init__(self,adapter=None,temporal=None):
        self.adapter=adapter or SMEGROWDataAdapter(); self.temporal=temporal or TemporalEventService()
        self.m2=GlobalSalesService(); self.m3=PeerBusinessService(); self.m4=PeerProductService(); self.m5=LocalLongTermService(); self.m6=LocalShortTermService(); self.m7=EnsembleService()
    def run(self,db,*,business_id:int,horizon_days:int=7,start_date=None):
        if horizon_days<1 or horizon_days>90: raise ValueError('horizon_days must be between 1 and 90.')
        profile=self.adapter.get_business_profile(db,business_id); category=profile['business_category']
        selected_lines=self.adapter.get_business_sales_lines(db,business_id,None); selected_daily=fill_daily_gaps(aggregate_daily_sales(selected_lines))
        readiness=assess_business_readiness(selected_lines); sub=self.adapter.get_subscription(db,business_id); caps=resolve_capabilities(sub.get('plan_name'),sub.get('planfeatures'))
        start=pd.Timestamp(start_date or (date.today()+timedelta(days=1))).normalize(); signals=[]
        if 'MODEL_2' in caps: signals.append(self.m2.predict(selected_daily=selected_daily,category=category,start_date=start,horizon_days=horizon_days,temporal_service=self.temporal))
        else: signals.append({'model_key':'MODEL_2','available':False,'reason':'Subscription does not include Model 2.'})
        all_lines=None; all_daily=None
        if {'MODEL_3','MODEL_4'} & caps:
            all_lines=self.adapter.get_all_recent_sales_lines(db, 240); all_daily=fill_daily_gaps(aggregate_daily_sales(all_lines))
            if not all_lines.empty:
                category_map=all_lines[['business_id','business_category']].drop_duplicates('business_id').set_index('business_id')['business_category'].to_dict()
                all_daily['business_category']=all_daily['business_id'].map(category_map)
        if 'MODEL_3' in caps: signals.append(self.m3.predict(business_id=business_id,selected_daily=selected_daily,all_daily=all_daily if all_daily is not None else pd.DataFrame(),category=category,start_date=start,horizon_days=horizon_days))
        if 'MODEL_4' in caps: signals.append(self.m4.predict(business_id=business_id,selected_lines=selected_lines,selected_daily=selected_daily,all_lines=all_lines if all_lines is not None else pd.DataFrame(),start_date=start,horizon_days=horizon_days))
        if 'MODEL_5' in caps: signals.append(self.m5.predict(business_id=business_id,daily=selected_daily,readiness=readiness,start_date=start,horizon_days=horizon_days,temporal_service=self.temporal))
        if 'MODEL_6' in caps: signals.append(self.m6.predict(business_id=business_id,daily=selected_daily,readiness=readiness,start_date=start,horizon_days=horizon_days,temporal_service=self.temporal))
        final=self.m7.combine(signals,readiness=readiness)
        return {'business':profile,'subscription':{'plan_name':sub.get('plan_name','FREE'),'capabilities':sorted(caps)},'readiness':readiness,
                'forecast_start':start.date().isoformat(),'horizon_days':int(horizon_days),'model_signals':signals,'final_forecast':final}
