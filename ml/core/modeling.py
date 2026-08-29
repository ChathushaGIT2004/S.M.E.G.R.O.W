from __future__ import annotations
from datetime import datetime, timezone
import numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor, ExtraTreesRegressor
from sklearn.metrics import mean_absolute_error
from .features import fill_daily_gaps, temporal_numeric_columns
from .metrics import mae, rmse, wape, quality_from_wape

DEFAULT_LAGS=[1,2,3,7,14,28]
DEFAULT_ROLLS=[7,14,28]

def _lag_frame(daily, temporal_service, lags=None, rolls=None):
    lags=lags or DEFAULT_LAGS; rolls=rolls or DEFAULT_ROLLS
    d=fill_daily_gaps(daily).copy(); d=d.sort_values('date').reset_index(drop=True)
    ctx=temporal_service.get_context(d['date'].min(),d['date'].max())
    x=d.merge(ctx,on='date',how='left',validate='many_to_one')
    for lag in lags: x[f'revenue_lag_{lag}']=x['daily_revenue'].shift(lag)
    for r in rolls:
        x[f'revenue_roll_mean_{r}']=x['daily_revenue'].shift(1).rolling(r,min_periods=max(2,r//3)).mean()
        x[f'revenue_roll_std_{r}']=x['daily_revenue'].shift(1).rolling(r,min_periods=max(2,r//3)).std().fillna(0)
    x['recent_growth_7_28']=(x['revenue_roll_mean_7']/(x.get('revenue_roll_mean_28',1)+1e-6)-1).clip(-3,3)
    feature_cols=temporal_numeric_columns(x)+[c for c in x.columns if c.startswith('revenue_lag_') or c.startswith('revenue_roll_')]+['recent_growth_7_28']
    feature_cols=list(dict.fromkeys(feature_cols))
    x=x.dropna(subset=[f'revenue_lag_{max(lags)}']).copy()
    for c in feature_cols: x[c]=pd.to_numeric(x[c],errors='coerce').replace([np.inf,-np.inf],np.nan).fillna(0.0)
    return x, feature_cols

def train_autoregressive(daily, temporal_service, *, recent_days=None, random_state=42):
    d=daily.copy(); d['date']=pd.to_datetime(d['date']).dt.normalize(); d=d.sort_values('date')
    if recent_days and len(d):
        cutoff=d['date'].max()-pd.Timedelta(days=int(recent_days)-1); d=d[d['date']>=cutoff]
    frame, features=_lag_frame(d,temporal_service)
    if len(frame)<40: raise ValueError(f'Not enough model-ready daily rows after lagging: {len(frame)}')
    split=max(int(len(frame)*0.80),1); split=min(split,len(frame)-1)
    train=frame.iloc[:split]; val=frame.iloc[split:]
    Xtr=train[features]; ytr=train['daily_revenue'].astype(float); Xv=val[features]; yv=val['daily_revenue'].astype(float)
    candidates={
        'HistGradientBoosting': HistGradientBoostingRegressor(max_iter=250,learning_rate=0.05,l2_regularization=0.1,random_state=random_state),
        'RandomForest': RandomForestRegressor(n_estimators=180,max_depth=14,min_samples_leaf=2,n_jobs=-1,random_state=random_state),
        'ExtraTrees': ExtraTreesRegressor(n_estimators=180,max_depth=16,min_samples_leaf=2,n_jobs=-1,random_state=random_state),
    }
    scored=[]
    for name,model in candidates.items():
        model.fit(Xtr,ytr); pred=np.maximum(0,model.predict(Xv))
        scored.append((wape(yv,pred),name,model,{'mae':mae(yv,pred),'rmse':rmse(yv,pred),'wape':wape(yv,pred)}))
    scored.sort(key=lambda z:z[0]); _,name,best,metrics=scored[0]
    # refit on all rows
    best.fit(frame[features],frame['daily_revenue'].astype(float))
    history=fill_daily_gaps(d)[['date','daily_revenue']].sort_values('date').tail(90).copy()
    return {
        'algorithm':name,'model':best,'feature_columns':features,'lags':DEFAULT_LAGS,'rolls':DEFAULT_ROLLS,
        'history_tail':history,'metrics':metrics,'quality':quality_from_wape(metrics['wape']),
        'training_rows':int(len(frame)),'training_data_until':d['date'].max().date().isoformat(),
        'trained_at_utc':datetime.now(timezone.utc).isoformat(),
    }

def recursive_forecast(bundle, temporal_service, start_date, horizon_days):
    model=bundle['model']; features=bundle['feature_columns']; lags=bundle.get('lags',DEFAULT_LAGS); rolls=bundle.get('rolls',DEFAULT_ROLLS)
    hist=bundle['history_tail'].copy(); hist['date']=pd.to_datetime(hist['date']).dt.normalize(); hist=hist.sort_values('date')
    values=list(pd.to_numeric(hist['daily_revenue'],errors='coerce').fillna(0.0).astype(float))
    start=pd.Timestamp(start_date).normalize(); out=[]
    ctx=temporal_service.get_context(start,start+pd.Timedelta(days=int(horizon_days)-1)).set_index('date')
    for i in range(int(horizon_days)):
        dt=start+pd.Timedelta(days=i); row={}
        if dt in ctx.index:
            c=ctx.loc[dt]
            if isinstance(c,pd.DataFrame): c=c.iloc[0]
            for col in temporal_numeric_columns(ctx.reset_index()): row[col]=float(c.get(col,0) or 0)
        for lag in lags: row[f'revenue_lag_{lag}']=float(values[-lag]) if len(values)>=lag else 0.0
        for r in rolls:
            arr=np.asarray(values[-r:],dtype=float) if values else np.asarray([0.0])
            row[f'revenue_roll_mean_{r}']=float(arr.mean())
            row[f'revenue_roll_std_{r}']=float(arr.std())
        row['recent_growth_7_28']=float(row.get('revenue_roll_mean_7',0)/(row.get('revenue_roll_mean_28',0)+1e-6)-1)
        X=pd.DataFrame([{f:row.get(f,0.0) for f in features}]); pred=max(0.0,float(model.predict(X)[0])); values.append(pred)
        out.append({'date':dt.date().isoformat(),'predicted_revenue':round(pred,2)})
    return out
