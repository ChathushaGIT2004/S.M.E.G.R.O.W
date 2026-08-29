from __future__ import annotations
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

class BusinessPerformanceService:
    def __init__(self,adapter=None):
        if adapter is None:
            from ml.core.backend_client import SMEGROWDataAdapter
            adapter=SMEGROWDataAdapter()
        self.adapter=adapter

    @staticmethod
    def _clip(v): return max(0.0,min(100.0,float(v)))

    def analyze(self,db,*,business_id,lookback_days=90):
        current=self.adapter.get_business_sales_lines(db,business_id,days=lookback_days)
        extended=self.adapter.get_business_sales_lines(db,business_id,days=lookback_days*2)
        inventory=self.adapter.get_inventory_items(db,business_id)
        feedback=self.adapter.get_feedbacks(db,business_id,days=lookback_days)
        finance=self.adapter.get_business_financial_snapshot(db,business_id,lookback_days)
        if extended is None or extended.empty:
            return {'available':False,'reason':'No valid invoice history is available for business performance analysis.'}
        x=extended.copy(); x['date']=pd.to_datetime(x['date']); cutoff=x['date'].max()-pd.Timedelta(days=lookback_days-1)
        cur=x[x['date']>=cutoff]; prev=x[x['date']<cutoff]
        revenue=float(cur['sales_revenue'].sum()); prev_revenue=float(prev['sales_revenue'].sum())
        profit=float(cur['gross_profit'].sum()); margin=(profit/revenue*100) if revenue>0 else 0.0
        growth=((revenue-prev_revenue)/prev_revenue*100) if prev_revenue>0 else (100.0 if revenue>0 else 0.0)
        expenses=float(finance.get('expenses',0)); payroll=float(finance.get('payroll',0)); operating_burden=((expenses+payroll)/revenue*100) if revenue>0 else 100.0
        low_stock=0; inv_count=0
        if inventory is not None and not inventory.empty:
            inv_count=len(inventory); low_stock=int((inventory['current_stock']<=inventory['reorder_level']).sum())
        low_stock_ratio=(low_stock/inv_count) if inv_count else 0.0
        avg_rating=float(pd.to_numeric(feedback['rating'],errors='coerce').mean()) if feedback is not None and not feedback.empty else 3.5
        annualized=max(revenue*(365/max(lookback_days,1)),1.0); debt_ratio=float(finance.get('outstanding_loans',0))/annualized
        components={
            'sales_growth':self._clip(50+growth*1.25),
            'gross_margin':self._clip(margin/30*100),
            'operating_cost_control':self._clip(100-operating_burden),
            'inventory_health':self._clip(100-low_stock_ratio*100),
            'customer_feedback':self._clip(avg_rating/5*100),
            'debt_burden':self._clip(100-debt_ratio*100),
        }
        weights={'sales_growth':0.25,'gross_margin':0.25,'operating_cost_control':0.15,'inventory_health':0.15,'customer_feedback':0.10,'debt_burden':0.10}
        score=sum(components[k]*weights[k] for k in weights)
        # Automatic anomaly detection on weekly operating behavior when enough history exists.
        anomaly={'available':False,'is_anomaly':False,'score':None}
        y=x.copy(); y['week']=y['date'].dt.to_period('W').dt.start_time
        weekly=(y.groupby('week',as_index=False).agg(revenue=('sales_revenue','sum'),profit=('gross_profit','sum'),quantity=('quantity','sum'),invoice_count=('document_id','nunique')).sort_values('week'))
        if len(weekly)>=12:
            feats=weekly[['revenue','profit','quantity','invoice_count']].astype(float).fillna(0.0)
            model=IsolationForest(n_estimators=120,contamination='auto',random_state=42); model.fit(feats)
            raw=float(model.decision_function(feats.tail(1))[0]); pred=int(model.predict(feats.tail(1))[0])
            anomaly={'available':True,'is_anomaly':pred==-1,'score':round(raw,5),'weeks_analyzed':int(len(weekly)),'algorithm':'IsolationForest'}
            if pred==-1: score=max(0.0,score-5.0)
        risk='LOW' if score>=70 else 'MEDIUM' if score>=45 else 'HIGH'
        weakest=sorted(components.items(),key=lambda z:z[1])[:2]
        actions=[f"Improve {k.replace('_',' ')}; its current component score is {v:.1f}/100." for k,v in weakest]
        if anomaly.get('is_anomaly'): actions.insert(0,'Recent weekly business behavior is unusual compared with the business history; review sales, stock and expense records for the cause.')
        return {
            'available':True,'business_id':business_id,'lookback_days':int(lookback_days),'business_health_score':round(score,2),'risk_level':risk,
            'components':{k:round(v,2) for k,v in components.items()},'weights':weights,
            'metrics':{'revenue':round(revenue,2),'previous_revenue':round(prev_revenue,2),'sales_growth_percent':round(growth,2),'gross_profit':round(profit,2),
                       'gross_margin_percent':round(margin,2),'expenses':round(expenses,2),'payroll':round(payroll,2),'operating_burden_percent':round(operating_burden,2),
                       'low_stock_count':low_stock,'inventory_item_count':inv_count,'average_feedback_rating':round(avg_rating,2),
                       'outstanding_loans':round(float(finance.get('outstanding_loans',0)),2),'asset_value':round(float(finance.get('asset_value',0)),2)},
            'anomaly_detection':anomaly,'confidence':round(min(0.95,0.55+min(len(weekly),26)/65),4),'actions':actions,
            'model_name':'SMEGROW Business Performance Intelligence','model_version':'1.0','algorithm':'WEIGHTED_KPI_SCORE_PLUS_ISOLATION_FOREST',
        }
