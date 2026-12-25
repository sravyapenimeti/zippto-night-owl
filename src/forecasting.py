import pandas as pd
import numpy as np
from statsmodels.tsa.holtwinters import ExponentialSmoothing

def forecast_night_demand(orders, horizon_days=28):
    launch=pd.Timestamp("2026-09-28",tz="Asia/Kolkata")
    d=orders[(orders["is_night"]) & (orders["created_at_ist"]>=launch)].copy()
    if d.empty: return pd.DataFrame(columns=["date","forecast_orders","lower_95","upper_95"])
    d["date"]=d["created_at_ist"].dt.date
    ts=d.groupby("date").size().asfreq("D",fill_value=0)
    if len(ts)<14:
        pred=np.repeat(ts.mean(),horizon_days)
        sigma=max(float(ts.std(ddof=1)) if len(ts)>1 else 1,1)
        lower=np.maximum(0,pred-1.96*sigma); upper=pred+1.96*sigma
    else:
        try:
            model=ExponentialSmoothing(ts,trend="add",seasonal="add",seasonal_periods=7,initialization_method="estimated").fit(optimized=True)
            pred=np.maximum(0,model.forecast(horizon_days).to_numpy())
            resid=ts-model.fittedvalues
            sigma=float(resid.std(ddof=1))
            lower=np.maximum(0,pred-1.96*sigma); upper=pred+1.96*sigma
        except Exception:
            pred=np.repeat(ts.tail(28).mean(),horizon_days)
            sigma=max(float(ts.std(ddof=1)),1)
            lower=np.maximum(0,pred-1.96*sigma); upper=pred+1.96*sigma
    dates=pd.date_range(ts.index[-1]+pd.Timedelta(days=1),periods=horizon_days)
    return pd.DataFrame({"date":dates,"forecast_orders":pred,"lower_95":lower,"upper_95":upper})
