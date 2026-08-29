import numpy as np
import pandas as pd

def create_calendar_features(dates):
    d = pd.Series(pd.to_datetime(dates), name="date").reset_index(drop=True)
    df = pd.DataFrame({"date": d})
    df["year"] = df["date"].dt.year.astype(int)
    df["month"] = df["date"].dt.month.astype(int)
    df["day"] = df["date"].dt.day.astype(int)
    df["day_of_week"] = df["date"].dt.day_name()
    df["day_of_week_num"] = df["date"].dt.dayofweek.astype(int)
    df["week_of_year"] = df["date"].dt.isocalendar().week.astype(int)
    df["quarter"] = df["date"].dt.quarter.astype(int)
    df["is_weekend"] = df["day_of_week_num"].isin([5,6]).astype(int)
    df["is_month_start"] = df["date"].dt.is_month_start.astype(int)
    df["is_month_end"] = df["date"].dt.is_month_end.astype(int)
    df["is_salary_period"] = ((df["day"] >= 25) | (df["day"] <= 5)).astype(int)
    df["month_sin"] = np.sin(2*np.pi*df["month"]/12)
    df["month_cos"] = np.cos(2*np.pi*df["month"]/12)
    df["dow_sin"] = np.sin(2*np.pi*df["day_of_week_num"]/7)
    df["dow_cos"] = np.cos(2*np.pi*df["day_of_week_num"]/7)
    return df
