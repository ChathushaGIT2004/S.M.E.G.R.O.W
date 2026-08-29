from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler


@dataclass
class FinancialAnomalyConfig:
    minimum_events: int = 30
    contamination: float = 0.05
    random_state: int = 42
    n_estimators: int = 220


class FinancialAnomalyService:
    """Per-business unsupervised financial anomaly detector.

    The model is trained at inference time on the active business's own
    financial history. This is intentional: an amount that is normal for one
    SME may be unusual for another. No labelled anomaly dataset is required.
    """

    def __init__(self, adapter=None, config: FinancialAnomalyConfig | None = None):
        if adapter is None:
            from ml.core.backend_client import SMEGROWDataAdapter
            adapter = SMEGROWDataAdapter()
        self.adapter = adapter
        self.config = config or FinancialAnomalyConfig()

    @staticmethod
    def _safe_text(value: Any, fallback: str = "UNKNOWN") -> str:
        text = str(value or "").strip()
        return text.upper() if text else fallback

    @staticmethod
    def _robust_z(values: pd.Series) -> pd.Series:
        x = pd.to_numeric(values, errors="coerce").fillna(0.0).astype(float)
        median = float(x.median())
        mad = float((x - median).abs().median())
        if mad <= 1e-9:
            std = float(x.std(ddof=0))
            if std <= 1e-9:
                return pd.Series(np.zeros(len(x)), index=x.index, dtype=float)
            return (x - float(x.mean())) / std
        return 0.6745 * (x - median) / mad

    @staticmethod
    def _normalize_strength(raw: pd.Series) -> pd.Series:
        # IsolationForest decision_function: lower/negative = more anomalous.
        severity = (-pd.to_numeric(raw, errors="coerce").fillna(0.0)).clip(lower=0.0)
        if float(severity.max()) <= 1e-12:
            return pd.Series(np.zeros(len(severity)), index=severity.index, dtype=float)
        lo = float(severity.min())
        hi = float(severity.max())
        if hi - lo <= 1e-12:
            return pd.Series(np.where(severity > 0, 1.0, 0.0), index=severity.index, dtype=float)
        return ((severity - lo) / (hi - lo)).clip(0.0, 1.0)

    def _prepare(self, events: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
        x = events.copy()
        required = {"event_id", "event_date", "amount"}
        missing = required - set(x.columns)
        if missing:
            raise ValueError(f"Financial event data is missing required columns: {sorted(missing)}")

        x["event_date"] = pd.to_datetime(x["event_date"], errors="coerce")
        x["amount"] = pd.to_numeric(x["amount"], errors="coerce")
        x = x.dropna(subset=["event_id", "event_date", "amount"])
        x = x[x["amount"] >= 0].copy()
        if x.empty:
            return x, pd.DataFrame()

        for col in ["event_kind", "direction", "method", "category", "reference_type"]:
            if col not in x.columns:
                x[col] = "UNKNOWN"
            x[col] = x[col].map(self._safe_text)

        if "description" not in x.columns:
            x["description"] = ""
        x["description"] = x["description"].fillna("").astype(str)

        x = x.sort_values(["event_date", "event_id"]).reset_index(drop=True)
        x["weekday"] = x["event_date"].dt.weekday.astype(float)
        x["month"] = x["event_date"].dt.month.astype(float)
        x["is_weekend"] = (x["weekday"] >= 5).astype(float)
        x["amount_log"] = np.log1p(x["amount"].clip(lower=0.0))
        x["amount_robust_z"] = self._robust_z(x["amount"])
        x["days_since_previous"] = (
            x["event_date"].diff().dt.total_seconds().div(86400).fillna(0).clip(lower=0, upper=365)
        )

        # Compare each transaction with the business's recent historical scale.
        rolling_median = x["amount"].shift(1).rolling(window=20, min_periods=5).median()
        global_median = max(float(x["amount"].median()), 1.0)
        x["recent_median"] = rolling_median.fillna(global_median).clip(lower=1.0)
        x["amount_vs_recent"] = (x["amount"] / x["recent_median"]).clip(0, 100)

        base = x[[
            "amount_log", "amount_robust_z", "amount_vs_recent", "weekday",
            "month", "is_weekend", "days_since_previous",
        ]].astype(float)
        categorical = pd.get_dummies(
            x[["event_kind", "direction", "method", "category", "reference_type"]],
            prefix=["kind", "dir", "method", "category", "ref"],
            dtype=float,
        )
        features = pd.concat([base, categorical], axis=1).replace([np.inf, -np.inf], 0).fillna(0.0)
        scaled = pd.DataFrame(
            StandardScaler().fit_transform(features),
            columns=features.columns,
            index=features.index,
        )
        return x, scaled

    def _reason(self, row: pd.Series, category_counts: dict[str, int], method_counts: dict[str, int]) -> list[str]:
        reasons: list[str] = []
        z = abs(float(row.get("amount_robust_z") or 0))
        ratio = float(row.get("amount_vs_recent") or 0)
        if z >= 3.5:
            reasons.append("Amount is far from the business's normal transaction range.")
        elif ratio >= 3.0:
            reasons.append("Amount is much larger than the recent typical transaction amount.")
        if category_counts.get(str(row.get("category")), 0) <= 2:
            reasons.append("This expense/transaction category is rare in the business history.")
        if method_counts.get(str(row.get("method")), 0) <= 2:
            reasons.append("This payment method is rarely used by the business.")
        if float(row.get("is_weekend") or 0) >= 1:
            reasons.append("The transaction occurred on a weekend.")
        if not reasons:
            reasons.append("The combination of amount, timing and transaction attributes differs from normal business behaviour.")
        return reasons[:3]

    def analyze(self, db, *, business_id: int, lookback_days: int = 365, max_results: int = 20) -> dict:
        lookback_days = int(max(30, min(int(lookback_days), 3650)))
        max_results = int(max(1, min(int(max_results), 100)))
        events = self.adapter.get_financial_events(db, business_id, days=lookback_days)
        if events is None or events.empty:
            return {
                "available": False,
                "reason": "No financial transaction history is available for anomaly detection.",
                "business_id": business_id,
                "lookback_days": lookback_days,
            }

        clean, features = self._prepare(events)
        if len(clean) < self.config.minimum_events:
            return {
                "available": False,
                "reason": f"At least {self.config.minimum_events} valid financial events are required; only {len(clean)} are available.",
                "business_id": business_id,
                "lookback_days": lookback_days,
                "event_count": int(len(clean)),
                "minimum_events": self.config.minimum_events,
            }

        contamination = min(0.10, max(0.02, self.config.contamination))
        model = IsolationForest(
            n_estimators=self.config.n_estimators,
            contamination=contamination,
            random_state=self.config.random_state,
        )
        preds = model.fit_predict(features)
        decision = pd.Series(model.decision_function(features), index=clean.index)
        strength = self._normalize_strength(decision)

        clean["is_anomaly"] = preds == -1
        clean["anomaly_score"] = strength
        clean["model_decision"] = decision

        category_counts = clean["category"].value_counts().to_dict()
        method_counts = clean["method"].value_counts().to_dict()
        anomalies = clean[clean["is_anomaly"]].copy().sort_values(
            ["anomaly_score", "event_date"], ascending=[False, False]
        )

        last_date = clean["event_date"].max()
        recent_cutoff = last_date - pd.Timedelta(days=30)
        recent_anomalies = anomalies[anomalies["event_date"] >= recent_cutoff]
        anomaly_rate = float(len(anomalies) / len(clean))
        top_score = float(anomalies["anomaly_score"].max()) if not anomalies.empty else 0.0

        if len(recent_anomalies) >= 3 or top_score >= 0.85:
            risk_level = "HIGH"
        elif len(recent_anomalies) >= 1 or anomaly_rate >= 0.04:
            risk_level = "MEDIUM"
        else:
            risk_level = "LOW"

        items = []
        for _, row in anomalies.head(max_results).iterrows():
            items.append({
                "event_id": str(row["event_id"]),
                "event_kind": row["event_kind"],
                "event_date": row["event_date"].date().isoformat(),
                "amount": round(float(row["amount"]), 2),
                "direction": row["direction"],
                "method": row["method"],
                "category": row["category"],
                "reference_type": row["reference_type"],
                "description": row.get("description") or "",
                "anomaly_score": round(float(row["anomaly_score"]), 4),
                "reasons": self._reason(row, category_counts, method_counts),
            })

        confidence = min(0.95, 0.55 + min(len(clean), 250) / 625)
        actions = []
        if items:
            actions.extend([
                "Review the highest-scoring unusual transactions and confirm that the amount, category and payment method are correct.",
                "Check for duplicate entries, incorrect amounts, unauthorized payments or unusual supplier activity before taking corrective action.",
            ])
        else:
            actions.append("No strong financial anomalies were detected in the selected history; continue monitoring as new transactions are recorded.")

        return {
            "available": True,
            "business_id": business_id,
            "lookback_days": lookback_days,
            "event_count": int(len(clean)),
            "anomaly_count": int(len(anomalies)),
            "recent_30_day_anomaly_count": int(len(recent_anomalies)),
            "anomaly_rate": round(anomaly_rate, 4),
            "risk_level": risk_level,
            "highest_anomaly_score": round(top_score, 4),
            "anomalies": items,
            "confidence": round(confidence, 4),
            "actions": actions,
            "model_name": "SMEGROW Financial Anomaly Detection",
            "model_version": "1.0",
            "algorithm": "ISOLATION_FOREST_PLUS_ROBUST_FINANCIAL_FEATURES",
            "training_mode": "PER_BUSINESS_AUTOMATIC_UNSUPERVISED",
            "minimum_events": self.config.minimum_events,
        }
