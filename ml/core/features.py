from __future__ import annotations
import re, numpy as np, pandas as pd

TEMPORAL_BASE = [
    'year','month','day','day_of_week_num','week_of_year','quarter','is_weekend',
    'is_month_start','is_month_end','is_salary_period','month_sin','month_cos','dow_sin','dow_cos',
    'has_event','event_count','has_multiple_events','max_event_intensity','sum_event_intensity',
    'avg_event_intensity','is_public_holiday','is_school_related','is_religious','is_commercial',
    'is_government_event','has_pre_event_window','has_post_event_window'
]

def normalize_item_name(v):
    s=re.sub(r'[^a-z0-9]+',' ',str(v or '').lower()).strip()
    return re.sub(r'\s+',' ',s)

def aggregate_daily_sales(lines: pd.DataFrame) -> pd.DataFrame:
    if lines is None or lines.empty:
        return pd.DataFrame(columns=['business_id','date','daily_revenue','daily_quantity','invoice_count','line_count','unique_items','unique_customers','daily_gross_profit'])
    x=lines.copy(); x['date']=pd.to_datetime(x['date'],errors='coerce').dt.normalize(); x=x.dropna(subset=['date'])
    for c in ['sales_revenue','quantity','gross_profit']:
        if c not in x: x[c]=0.0
        x[c]=pd.to_numeric(x[c],errors='coerce').fillna(0.0)
    group_cols=['business_id','date'] if 'business_id' in x else ['date']
    out=x.groupby(group_cols,as_index=False).agg(
        daily_revenue=('sales_revenue','sum'), daily_quantity=('quantity','sum'),
        invoice_count=('document_id','nunique') if 'document_id' in x else ('date','size'),
        line_count=('date','size'),
        unique_items=('item_name','nunique') if 'item_name' in x else ('date','size'),
        unique_customers=('customer_id','nunique') if 'customer_id' in x else ('date','size'),
        daily_gross_profit=('gross_profit','sum'),
    )
    return out.sort_values(group_cols).reset_index(drop=True)

def fill_daily_gaps(daily: pd.DataFrame) -> pd.DataFrame:
    if daily is None or daily.empty: return daily.copy()
    frames=[]
    group_key='business_id' if 'business_id' in daily else None
    groups=daily.groupby(group_key) if group_key else [(None,daily)]
    for bid,g in groups:
        g=g.copy(); g['date']=pd.to_datetime(g['date']).dt.normalize(); g=g.sort_values('date')
        idx=pd.date_range(g['date'].min(),g['date'].max(),freq='D')
        g=g.set_index('date').reindex(idx).rename_axis('date').reset_index()
        if group_key: g[group_key]=bid
        for c in ['daily_revenue','daily_quantity','invoice_count','line_count','unique_items','unique_customers','daily_gross_profit']:
            if c in g: g[c]=pd.to_numeric(g[c],errors='coerce').fillna(0.0)
        frames.append(g)
    return pd.concat(frames,ignore_index=True)

def business_baseline(daily: pd.DataFrame, days=28) -> float:
    if daily is None or daily.empty: return 0.0
    g=daily.copy(); g['date']=pd.to_datetime(g['date']); g=g.sort_values('date')
    vals=pd.to_numeric(g['daily_revenue'],errors='coerce').fillna(0.0).tail(days)
    positive=vals[vals>0]
    return float(positive.median() if len(positive) else vals.mean())

def temporal_numeric_columns(df: pd.DataFrame):
    cols=[]
    for c in df.columns:
        if c in TEMPORAL_BASE or c.startswith('is_') or c.startswith('days_to_') or c.startswith('days_after_'):
            if pd.api.types.is_numeric_dtype(df[c]): cols.append(c)
    return sorted(set(cols))


def compact_temporal_numeric_columns(df: pd.DataFrame):
    """Compact ML-safe Model 1 features without hundreds of distance columns."""
    cols=[]
    for c in df.columns:
        if c in TEMPORAL_BASE or c.startswith('is_pre_') or c.startswith('is_post_') or c.startswith('is_'):
            if pd.api.types.is_numeric_dtype(df[c]):
                cols.append(c)
    return sorted(set(cols))
