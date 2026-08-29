from __future__ import annotations
import numpy as np
import pandas as pd
from ml.core.features import TEMPORAL_BASE


def prepare_global_demand(df: pd.DataFrame, temporal_service):
    """Learn category/event quantity multipliers from multi-business history.

    Product-specific scale is handled at inference by each product's local
    baseline. The global model therefore learns how total units for a business
    category move with calendar/event context, which is faster and more robust
    than fitting thousands of external product names.
    """
    required=['source_business_id','business_category','date','quantity_sold']
    missing=[c for c in required if c not in df.columns]
    if missing: raise ValueError(f'Global demand data missing columns: {missing}')
    x=df.copy(); x['date']=pd.to_datetime(x['date'],errors='coerce').dt.normalize(); x=x.dropna(subset=['date'])
    x['quantity_sold']=pd.to_numeric(x['quantity_sold'],errors='coerce').fillna(0.0).clip(lower=0)
    g=(x.groupby(['source_business_id','business_category','date'],as_index=False)
         .agg(daily_quantity=('quantity_sold','sum'))
         .sort_values(['source_business_id','business_category','date']))
    grouped=g.groupby(['source_business_id','business_category'],sort=False)['daily_quantity']
    shifted=grouped.shift(1)
    baseline=(shifted.groupby([g['source_business_id'],g['business_category']],sort=False)
              .rolling(14,min_periods=5).median().reset_index(level=[0,1],drop=True))
    g['demand_factor']=(g['daily_quantity']/(baseline+1e-6)).replace([np.inf,-np.inf],np.nan).clip(0.05,5.0)
    g.loc[baseline<=0,'demand_factor']=np.nan
    frame=g.dropna(subset=['demand_factor']).sort_values('date').reset_index(drop=True)
    if frame.empty: raise ValueError('No model-ready global demand rows after normalization.')
    ctx=temporal_service.get_context(frame['date'].min(),frame['date'].max())
    numeric=[]
    for col in ctx.columns:
        if not pd.api.types.is_numeric_dtype(ctx[col]): continue
        if col in TEMPORAL_BASE: numeric.append(col)
        elif col.startswith('is_') and not col.startswith('is_pre_') and not col.startswith('is_post_'): numeric.append(col)
    numeric=sorted(set(numeric))
    out=frame.merge(ctx[['date']+numeric],on='date',how='left',validate='many_to_one')
    return out,numeric
