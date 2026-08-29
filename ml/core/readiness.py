from __future__ import annotations
import pandas as pd

def _clip(v): return max(0.0,min(1.0,float(v)))

def assess_business_readiness(sales_lines: pd.DataFrame) -> dict:
    if sales_lines is None or sales_lines.empty:
        return {"readiness_score":0.0,"short_term_ready":False,"long_term_ready":False,
                "history_days":0,"active_sales_days":0,"invoice_count":0,"months_covered":0,
                "continuity_score":0.0,"reason":"No valid invoice sales history."}
    df=sales_lines.copy()
    df['date']=pd.to_datetime(df['date'],errors='coerce').dt.normalize(); df=df.dropna(subset=['date'])
    if df.empty: return assess_business_readiness(pd.DataFrame())
    history_days=int((df['date'].max()-df['date'].min()).days+1)
    active_days=int(df['date'].nunique())
    invoice_count=int(df['document_id'].nunique()) if 'document_id' in df else int(len(df))
    months=int(df['date'].dt.to_period('M').nunique())
    continuity=_clip(active_days/max(history_days,1))
    score=(
        _clip(history_days/365)*0.30 + _clip(active_days/180)*0.25 +
        _clip(invoice_count/500)*0.20 + _clip(months/12)*0.15 + continuity*0.10
    )
    short_ready=history_days>=90 and active_days>=45 and invoice_count>=100
    long_ready=history_days>=270 and active_days>=150 and invoice_count>=500 and months>=9
    return {
        "readiness_score":round(score,4),"short_term_ready":short_ready,"long_term_ready":long_ready,
        "history_days":history_days,"active_sales_days":active_days,"invoice_count":invoice_count,
        "months_covered":months,"continuity_score":round(continuity,4),
        "reason":"Ready." if short_ready else "More local sales history is required for a personalized model."
    }
