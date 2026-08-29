from pathlib import Path
import joblib
import pandas as pd
from .config import MODEL_FILE
from .engine import SriLankaTemporalEventEngine

class TemporalEventPredictor:
    def __init__(self, model_path=MODEL_FILE):
        self.model_path = Path(model_path)
        if not self.model_path.exists():
            raise FileNotFoundError("Model 1 artifact not found. Train Model 1 first.")
        self.bundle = joblib.load(self.model_path)
        self.engine = SriLankaTemporalEventEngine(self.bundle["seasonal_events"])

    @property
    def info(self):
        return {
            "model_name": self.bundle["model_name"],
            "model_version": self.bundle["model_version"],
            "model_type": self.bundle["model_type"],
            "coverage_start": self.bundle["coverage_start"],
            "coverage_end": self.bundle["coverage_end"],
            "event_type_count": len(self.bundle["event_types"]),
        }

    def generate_context(self, start_date, end_date=None):
        return self.engine.generate(start_date, end_date)

    def upcoming_events(self, reference_date, horizon_days=60):
        reference = pd.Timestamp(reference_date).normalize()
        horizon_end = reference + pd.Timedelta(days=int(horizon_days))
        events = self.bundle.get("seasonal_events")
        if events is None:
            return []
        frame = events.copy() if hasattr(events, "copy") else pd.DataFrame(events)
        if frame.empty:
            return []
        frame["start_date"] = pd.to_datetime(frame["start_date"], errors="coerce").dt.normalize()
        frame["end_date"] = pd.to_datetime(frame["end_date"], errors="coerce").dt.normalize()
        frame = frame.dropna(subset=["start_date", "end_date"]).copy()
        pre = pd.to_numeric(frame.get("pre_event_days", 0), errors="coerce").fillna(0).clip(lower=0).astype(int)
        frame["preparation_start"] = frame["start_date"] - pd.to_timedelta(pre, unit="D")
        mask = (frame["end_date"] >= reference) & (frame["preparation_start"] <= horizon_end)
        frame = frame.loc[mask].sort_values(["start_date", "end_date", "event_id"])
        return frame.to_dict(orient="records")

    def apply_to_dataframe(self, df, date_column="date"):
        if date_column not in df.columns:
            raise ValueError(f"Missing date column: {date_column}")

        data = df.copy()
        data[date_column] = pd.to_datetime(data[date_column], errors="coerce").dt.normalize()
        if data[date_column].isna().any():
            raise ValueError("Invalid date found in input DataFrame.")

        context = self.generate_context(
            data[date_column].min(),
            data[date_column].max()
        ).rename(columns={"date": "__temporal_date__"})

        result = data.merge(
            context,
            left_on=date_column,
            right_on="__temporal_date__",
            how="left",
            validate="many_to_one"
        )
        if result["__temporal_date__"].isna().any():
            raise ValueError("Some rows could not be event encoded.")

        return result.drop(columns=["__temporal_date__"])
