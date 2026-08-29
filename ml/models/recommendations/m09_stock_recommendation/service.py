from __future__ import annotations
import math
from ml.models.forecasting.m08_demand_forecast.service import DemandForecastService

class StockRecommendationService:
    def __init__(self, adapter=None, demand_service=None):
        if adapter is None:
            from ml.core.backend_client import SMEGROWDataAdapter
            adapter=SMEGROWDataAdapter()
        self.adapter=adapter; self.demand=demand_service or DemandForecastService(adapter=adapter)

    def recommend(self,db,*,business_id,horizon_days=14,lead_time_days=7,safety_days=3,inventory_id=None,max_items=25):
        if inventory_id is not None:
            forecasts=[self.demand.forecast_item(db,business_id=business_id,inventory_id=int(inventory_id),horizon_days=horizon_days)]
        else:
            forecasts=self.demand.forecast_business(db,business_id=business_id,horizon_days=horizon_days,max_items=max_items).get('items',[])
        recs=[]
        for f in forecasts:
            if not f.get('available'): continue
            inv=f.get('inventory') or {}; avg=float(f.get('average_daily_quantity') or 0)
            current=int(inv.get('current_stock') or 0); configured=int(inv.get('reorder_level') or 0)
            demand_during_lead=avg*float(lead_time_days); safety_stock=avg*float(safety_days)
            reorder_point=max(configured,int(math.ceil(demand_during_lead+safety_stock)))
            recommended=max(0,reorder_point-current)
            target_stock=int(math.ceil(avg*(float(lead_time_days)+float(safety_days)+max(7,float(horizon_days)/2))))
            recommended_to_target=max(recommended,max(0,target_stock-current))
            cover=(current/avg) if avg>0 else None
            if avg<=0: risk='LOW'
            elif current < demand_during_lead: risk='HIGH'
            elif current <= reorder_point: risk='MEDIUM'
            else: risk='LOW'
            cost=float(inv.get('cost_price') or 0); estimated_cost=round(recommended_to_target*cost,2) if cost>0 else None
            recs.append({
                'inventory_id':int(inv.get('inventory_id')),'item_name':inv.get('name'),'current_stock':current,
                'forecast_units':float(f.get('total_quantity') or 0),'average_daily_demand':round(avg,3),
                'lead_time_days':int(lead_time_days),'safety_days':int(safety_days),'configured_reorder_level':configured,
                'calculated_reorder_point':reorder_point,'recommended_order_quantity':int(recommended_to_target),
                'days_of_cover':round(cover,2) if cover is not None else None,'stockout_risk':risk,
                'estimated_purchase_cost_lkr':estimated_cost,'demand_confidence':float(f.get('confidence') or 0),
            })
        recs.sort(key=lambda x:({'HIGH':0,'MEDIUM':1,'LOW':2}.get(x['stockout_risk'],3),-x['recommended_order_quantity']))
        risk_counts={k:sum(1 for x in recs if x['stockout_risk']==k) for k in ['HIGH','MEDIUM','LOW']}
        total_cost=sum(float(x['estimated_purchase_cost_lkr'] or 0) for x in recs)
        confidence=sum(x['demand_confidence'] for x in recs)/len(recs) if recs else 0.0
        actions=[]
        high=[x for x in recs if x['stockout_risk']=='HIGH' and x['recommended_order_quantity']>0]
        if high: actions.append(f"Reorder {len(high)} high-risk item(s) first to reduce likely stockouts.")
        if total_cost>0: actions.append(f"Estimated replenishment cost for calculated recommendations is about LKR {total_cost:,.2f}; confirm supplier prices before ordering.")
        if not actions: actions.append('No urgent replenishment action is indicated by the current demand forecast.')
        return {
            'available':bool(recs),'business_id':business_id,'horizon_days':int(horizon_days),'lead_time_days':int(lead_time_days),'safety_days':int(safety_days),
            'recommendations':recs,'risk_counts':risk_counts,'total_estimated_purchase_cost_lkr':round(total_cost,2),
            'confidence':round(confidence,4),'risk_level':'HIGH' if risk_counts['HIGH'] else 'MEDIUM' if risk_counts['MEDIUM'] else 'LOW',
            'actions':actions,'model_name':'SMEGROW Demand-Aware Stock Recommendation Engine','model_version':'1.0',
            'algorithm':'DEMAND_FORECAST_PLUS_REORDER_POLICY',
        }
