from __future__ import annotations
from collections import defaultdict

BASE_WEIGHTS={'MODEL_2':0.25,'MODEL_3':0.15,'MODEL_4':0.10,'MODEL_5':0.25,'MODEL_6':0.25}

class EnsembleService:
    def combine(self, signals, *, readiness):
        valid=[s for s in signals if s and s.get('available') and s.get('daily_forecast')]
        if not valid: return {'available':False,'reason':'No forecasting model is currently available.','daily_forecast':[],'total_forecast':None,'weights':{}}
        raw={}
        for s in valid:
            k=s['model_key']; w=BASE_WEIGHTS.get(k,.1)*max(.05,float(s.get('confidence',.5)))*max(.05,float(s.get('quality',.5)))
            if k=='MODEL_5': w*=max(.2,float(readiness.get('readiness_score',0)))
            if k=='MODEL_6': w*=max(.35,float(readiness.get('readiness_score',0)))
            raw[k]=w
        z=sum(raw.values()) or 1.0; weights={k:v/z for k,v in raw.items()}
        by_date=defaultdict(list)
        for s in valid:
            w=weights[s['model_key']]
            for r in s['daily_forecast']: by_date[r['date']].append((float(r['predicted_revenue']),w,s['model_key']))
        daily=[]
        for d in sorted(by_date):
            vals=by_date[d]; den=sum(w for _,w,_ in vals) or 1.0; pred=sum(v*w for v,w,_ in vals)/den
            daily.append({'date':d,'predicted_revenue':round(pred,2)})
        confidence=sum(weights[s['model_key']]*float(s.get('confidence',.5)) for s in valid)
        return {'available':True,'forecast_type':'SALES_REVENUE','daily_forecast':daily,'total_forecast':round(sum(x['predicted_revenue'] for x in daily),2),
                'average_daily_forecast':round(sum(x['predicted_revenue'] for x in daily)/len(daily),2),'confidence':round(confidence,4),
                'weights':{k:round(v,4) for k,v in weights.items()},'models_used':[s['model_key'] for s in valid]}
