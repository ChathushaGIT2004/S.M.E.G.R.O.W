from __future__ import annotations

from datetime import datetime, timezone
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, ExtraTreesRegressor

from .features import compact_temporal_numeric_columns
from .metrics import mae, rmse, wape, quality_from_wape

DEFAULT_LAGS=[1,2,3,7,14,28]
DEFAULT_ROLLS=[7,14,28]


def fill_daily_target(df: pd.DataFrame, target_col: str) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame(columns=['date',target_col])
    x=df[['date',target_col]].copy()
    x['date']=pd.to_datetime(x['date'],errors='coerce').dt.normalize(); x=x.dropna(subset=['date'])
    x[target_col]=pd.to_numeric(x[target_col],errors='coerce').fillna(0.0).clip(lower=0)
    x=x.groupby('date',as_index=False)[target_col].sum().sort_values('date')
    idx=pd.date_range(x['date'].min(),x['date'].max(),freq='D')
    x=x.set_index('date').reindex(idx).rename_axis('date').reset_index()
    x[target_col]=pd.to_numeric(x[target_col],errors='coerce').fillna(0.0)
    return x


def build_autoregressive_frame(df, target_col, temporal_service, *, prefix='target', recent_days=None):
    d=fill_daily_target(df,target_col)
    if recent_days and not d.empty:
        cutoff=d['date'].max()-pd.Timedelta(days=int(recent_days)-1)
        d=d[d['date']>=cutoff].copy()
    if d.empty:
        return d, []
    ctx=temporal_service.get_context(d['date'].min(),d['date'].max())
    numeric=compact_temporal_numeric_columns(ctx)
    x=d.merge(ctx[['date']+numeric],on='date',how='left',validate='one_to_one')
    for lag in DEFAULT_LAGS:
        x[f'{prefix}_lag_{lag}']=x[target_col].shift(lag)
    for r in DEFAULT_ROLLS:
        prev=x[target_col].shift(1)
        x[f'{prefix}_roll_mean_{r}']=prev.rolling(r,min_periods=max(2,r//3)).mean()
        x[f'{prefix}_roll_std_{r}']=prev.rolling(r,min_periods=max(2,r//3)).std().fillna(0.0)
    x[f'{prefix}_growth_7_28']=(x[f'{prefix}_roll_mean_7']/(x[f'{prefix}_roll_mean_28']+1e-6)-1).clip(-3,3)
    features=(numeric+[c for c in x.columns if c.startswith(f'{prefix}_lag_') or c.startswith(f'{prefix}_roll_')]+[f'{prefix}_growth_7_28'])
    features=list(dict.fromkeys(features))
    x=x.dropna(subset=[f'{prefix}_lag_{max(DEFAULT_LAGS)}']).copy()
    for c in features:
        x[c]=pd.to_numeric(x[c],errors='coerce').replace([np.inf,-np.inf],np.nan).fillna(0.0)
    return x,features


def train_autoregressive_target(df, target_col, temporal_service, *, prefix='target', recent_days=None, random_state=42):
    frame,features=build_autoregressive_frame(df,target_col,temporal_service,prefix=prefix,recent_days=recent_days)
    if len(frame)<35:
        raise ValueError(f'Not enough model-ready daily rows after lagging: {len(frame)}')
    split=max(1,min(len(frame)-1,int(len(frame)*0.80)))
    train=frame.iloc[:split]; valid=frame.iloc[split:]
    candidates={
        'HistGradientBoosting':HistGradientBoostingRegressor(max_iter=180,learning_rate=0.06,max_leaf_nodes=31,l2_regularization=0.1,random_state=random_state),
        'ExtraTrees':ExtraTreesRegressor(n_estimators=120,max_depth=14,min_samples_leaf=2,n_jobs=-1,random_state=random_state),
    }
    scored=[]
    for name,model in candidates.items():
        model.fit(train[features],train[target_col].astype(float))
        pred=np.maximum(0.0,model.predict(valid[features]))
        metrics={'mae':mae(valid[target_col],pred),'rmse':rmse(valid[target_col],pred),'wape':wape(valid[target_col],pred)}
        scored.append((metrics['wape'],name,model,metrics))
    scored.sort(key=lambda z:z[0]); _,name,best,metrics=scored[0]
    best.fit(frame[features],frame[target_col].astype(float))
    history=fill_daily_target(df,target_col).tail(90).copy()
    return {
        'algorithm':name,'model':best,'feature_columns':features,'target_col':target_col,'prefix':prefix,
        'lags':DEFAULT_LAGS,'rolls':DEFAULT_ROLLS,'history_tail':history,'metrics':metrics,
        'quality':quality_from_wape(metrics['wape']),'training_rows':int(len(frame)),
        'training_data_until':pd.to_datetime(df['date']).max().date().isoformat(),
        'trained_at_utc':datetime.now(timezone.utc).isoformat(),
    }


def recursive_forecast_target(bundle, temporal_service, start_date, horizon_days, *, output_key='predicted_value'):
    model=bundle['model']; features=bundle['feature_columns']; target=bundle['target_col']; prefix=bundle.get('prefix','target')
    hist=bundle['history_tail'].copy(); hist['date']=pd.to_datetime(hist['date']).dt.normalize(); hist=hist.sort_values('date')
    values=list(pd.to_numeric(hist[target],errors='coerce').fillna(0.0).astype(float))
    start=pd.Timestamp(start_date).normalize(); end=start+pd.Timedelta(days=int(horizon_days)-1)
    ctx=temporal_service.get_context(start,end).set_index('date')
    compact=compact_temporal_numeric_columns(ctx.reset_index())
    out=[]
    for i in range(int(horizon_days)):
        dt=start+pd.Timedelta(days=i); row={}
        if dt in ctx.index:
            c=ctx.loc[dt]
            if isinstance(c,pd.DataFrame): c=c.iloc[0]
            for col in compact: row[col]=float(c.get(col,0) or 0)
        for lag in bundle.get('lags',DEFAULT_LAGS): row[f'{prefix}_lag_{lag}']=float(values[-lag]) if len(values)>=lag else 0.0
        for r in bundle.get('rolls',DEFAULT_ROLLS):
            arr=np.asarray(values[-r:] if values else [0.0],dtype=float)
            row[f'{prefix}_roll_mean_{r}']=float(arr.mean()); row[f'{prefix}_roll_std_{r}']=float(arr.std())
        row[f'{prefix}_growth_7_28']=float(row.get(f'{prefix}_roll_mean_7',0)/(row.get(f'{prefix}_roll_mean_28',0)+1e-6)-1)
        X=pd.DataFrame([{f:row.get(f,0.0) for f in features}])
        pred=max(0.0,float(model.predict(X)[0])); values.append(pred)
        out.append({'date':dt.date().isoformat(),output_key:round(pred,3)})
    return out
