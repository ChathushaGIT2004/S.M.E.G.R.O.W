from __future__ import annotations
from datetime import date,timedelta
import pandas as pd
from ml.models.forecasting.m01_temporal_context.predictor import TemporalEventPredictor

class ExternalRiskService:
    def __init__(self,predictor=None):
        self.predictor=predictor or TemporalEventPredictor()

    def analyze(self,*,start_date=None,horizon_days=30):
        start=pd.Timestamp(start_date or date.today()).normalize(); end=start+pd.Timedelta(days=int(horizon_days)-1)
        crisis=self.predictor.bundle.get('crisis_events')
        coverage_start=self.predictor.bundle.get('coverage_start'); coverage_end=self.predictor.bundle.get('coverage_end')
        if crisis is None or crisis.empty:
            return {'available':False,'reason':'No crisis/weather/disruption knowledge is stored in Model 1.','coverage_start':coverage_start,'coverage_end':coverage_end}
        c=crisis.copy(); c['start_date']=pd.to_datetime(c['start_date']); c['end_date']=pd.to_datetime(c['end_date'])
        overlap=c[(c['start_date']<=end)&(c['end_date']>=start)].copy()
        events=[]
        for _,r in overlap.iterrows():
            intensity=float(r.get('default_intensity') or 0.5)
            group=str(r.get('event_group') or 'OTHER').upper()
            confidence=str(r.get('confidence') or '').upper()
            confidence_factor={'HIGH':1.0,'MEDIUM':0.75,'LOW':0.5}.get(confidence,0.65)
            score=max(0,min(1,intensity*confidence_factor))
            events.append({'event_id':str(r.get('event_id')),'event_name':str(r.get('event_name')),'event_group':group,'event_type':str(r.get('event_type')),
                           'start_date':pd.Timestamp(r['start_date']).date().isoformat(),'end_date':pd.Timestamp(r['end_date']).date().isoformat(),
                           'intensity':round(intensity,3),'confidence':confidence or 'UNKNOWN','risk_score':round(score,3),'expected_direction':str(r.get('expected_direction') or 'UNKNOWN')})
        max_score=max([e['risk_score'] for e in events],default=0.0); avg=sum(e['risk_score'] for e in events)/len(events) if events else 0.0
        risk='HIGH' if max_score>=0.75 else 'MEDIUM' if max_score>=0.45 else 'LOW'
        within_coverage=end<=pd.Timestamp(coverage_end) if coverage_end else False
        actions=[]
        if events: actions.append(f"Review {len(events)} known disruption/weather/crisis event(s) overlapping the requested period before relying on normal sales patterns.")
        if not within_coverage: actions.append(f"Requested period extends beyond the verified external-event knowledge coverage ending {coverage_end}; unknown future crises cannot be predicted by this engine.")
        if not actions: actions.append('No verified crisis/weather/disruption event overlaps this requested period in the stored event knowledge.')
        confidence=0.85 if within_coverage else 0.45
        return {'available':True,'period_start':start.date().isoformat(),'period_end':end.date().isoformat(),'horizon_days':int(horizon_days),
                'risk_level':risk,'risk_score':round(max(max_score,avg),3),'event_count':len(events),'events':events,
                'knowledge_coverage_start':coverage_start,'knowledge_coverage_end':coverage_end,'within_verified_coverage':bool(within_coverage),
                'confidence':confidence,'actions':actions,'model_name':'SMEGROW External Risk Context Engine','model_version':'1.0','algorithm':'VERIFIED_EVENT_OVERLAP_RISK_SCORING'}
