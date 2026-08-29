import re
import numpy as np
import pandas as pd
from .features import create_calendar_features

def normalize_feature_name(value):
    value = re.sub(r"[^a-z0-9]+", "_", str(value).strip().lower())
    return re.sub(r"_+", "_", value).strip("_")

class SriLankaTemporalEventEngine:
    def __init__(self, events):
        self.events = events.copy()
        self.events["start_date"] = pd.to_datetime(self.events["start_date"])
        self.events["end_date"] = pd.to_datetime(self.events["end_date"])
        self.events["event_feature"] = self.events["event_type"].fillna(self.events["event_name"]).apply(normalize_feature_name)
        self.event_types = sorted(x for x in self.events["event_feature"].dropna().unique() if x)

    def generate(self, start_date, end_date=None):
        start = pd.Timestamp(start_date).normalize()
        end = pd.Timestamp(end_date).normalize() if end_date is not None else start
        if end < start:
            raise ValueError("end_date must be on or after start_date")

        context = create_calendar_features(pd.date_range(start, end, freq="D"))

        # Create the wide event feature block in one operation. This avoids
        # pandas DataFrame fragmentation warnings when 50+ event types are
        # expanded into active/pre/post/distance columns.
        base_defaults = {
            "has_event": 0,
            "event_count": 0,
            "has_multiple_events": 0,
            "max_event_intensity": 0.0,
            "sum_event_intensity": 0.0,
            "avg_event_intensity": 0.0,
            "is_public_holiday": 0,
            "is_school_related": 0,
            "is_religious": 0,
            "is_commercial": 0,
            "is_government_event": 0,
            "active_event_names": "",
            "active_event_types": "",
            "active_event_groups": "",
        }
        feature_defaults = {}
        for f in self.event_types:
            feature_defaults[f"is_{f}"] = 0
            feature_defaults[f"is_pre_{f}"] = 0
            feature_defaults[f"is_post_{f}"] = 0
            feature_defaults[f"days_to_{f}"] = np.nan
            feature_defaults[f"days_after_{f}"] = np.nan

        defaults = {**base_defaults, **feature_defaults}
        defaults = {
            key: value
            for key, value in defaults.items()
            if key not in context.columns
        }
        if defaults:
            extra = pd.DataFrame(
                {key: [value] * len(context) for key, value in defaults.items()},
                index=context.index,
            )
            context = pd.concat([context, extra], axis=1)

        def append_pipe(text, value):
            text = str(text).strip()
            if not text:
                return value
            parts = text.split("|")
            return text if value in parts else f"{text}|{value}"

        for _, e in self.events.iterrows():
            f = e["event_feature"]
            s = pd.Timestamp(e["start_date"]).normalize()
            t = pd.Timestamp(e["end_date"]).normalize()
            pre = int(e.get("pre_event_days", 0))
            post = int(e.get("post_event_days", 0))
            intensity = float(e.get("default_intensity", 0.5))

            active = (context["date"] >= s) & (context["date"] <= t)
            if active.any():
                context.loc[active, f"is_{f}"] = 1
                context.loc[active, "event_count"] += 1
                context.loc[active, "sum_event_intensity"] += intensity
                context.loc[active, "max_event_intensity"] = np.maximum(
                    context.loc[active, "max_event_intensity"].astype(float), intensity
                )
                for flag in ["is_public_holiday","is_school_related","is_religious","is_commercial","is_government_event"]:
                    if int(e.get(flag,0) or 0) == 1:
                        context.loc[active, flag] = 1
                idx = context.index[active]
                for col, val in [
                    ("active_event_names", str(e["event_name"])),
                    ("active_event_types", str(e["event_type"])),
                    ("active_event_groups", str(e["event_group"])),
                ]:
                    context.loc[idx, col] = context.loc[idx, col].apply(lambda x, v=val: append_pipe(x, v))

            if pre > 0:
                mask = (context["date"] >= s-pd.Timedelta(days=pre)) & (context["date"] <= s-pd.Timedelta(days=1))
                if mask.any():
                    context.loc[mask, f"is_pre_{f}"] = 1
                    new = (s-context.loc[mask,"date"]).dt.days.astype(float)
                    old = context.loc[mask,f"days_to_{f}"].astype(float)
                    context.loc[mask,f"days_to_{f}"] = np.where(old.isna(), new, np.minimum(old,new))

            if post > 0:
                mask = (context["date"] >= t+pd.Timedelta(days=1)) & (context["date"] <= t+pd.Timedelta(days=post))
                if mask.any():
                    context.loc[mask, f"is_post_{f}"] = 1
                    new = (context.loc[mask,"date"]-t).dt.days.astype(float)
                    old = context.loc[mask,f"days_after_{f}"].astype(float)
                    context.loc[mask,f"days_after_{f}"] = np.where(old.isna(), new, np.minimum(old,new))

        context["has_event"] = (context["event_count"] > 0).astype(int)
        context["has_multiple_events"] = (context["event_count"] > 1).astype(int)
        context["avg_event_intensity"] = np.where(
            context["event_count"] > 0,
            context["sum_event_intensity"]/context["event_count"],
            0.0
        )
        pre_cols = [f"is_pre_{f}" for f in self.event_types]
        post_cols = [f"is_post_{f}" for f in self.event_types]
        summary = pd.DataFrame(
            {
                "has_pre_event_window": (context[pre_cols].max(axis=1) > 0).astype(int) if pre_cols else 0,
                "has_post_event_window": (context[post_cols].max(axis=1) > 0).astype(int) if post_cols else 0,
            },
            index=context.index,
        )
        context = pd.concat([context, summary], axis=1)
        return context.copy()
