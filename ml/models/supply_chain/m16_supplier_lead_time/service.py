from __future__ import annotations

from dataclasses import dataclass
from math import sqrt
from statistics import median

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder


@dataclass
class LeadTimePrediction:
    days: float
    uncertainty: float
    confidence: float
    method: str
    sample_count: int
    metrics: dict


class SupplierLeadTimeService:
    """M16 - per-business supplier lead-time prediction.

    The service learns from completed supplier purchase orders when enough
    history exists. With sparse history it falls back to a supplier median,
    then a business median, then a conservative default policy.
    """

    MIN_MODEL_ORDERS = 20
    MIN_SUPPLIER_ORDERS = 3
    MAX_VALID_LEAD_DAYS = 180

    def __init__(self, adapter=None):
        if adapter is None:
            from ml.core.backend_client import SMEGROWDataAdapter
            adapter = SMEGROWDataAdapter()
        self.adapter = adapter

    @staticmethod
    def _orders(raw: pd.DataFrame) -> pd.DataFrame:
        if raw is None or raw.empty:
            return pd.DataFrame()
        x = raw.copy()
        for c in ["order_date", "expected_delivery_date", "actual_delivery_date"]:
            if c in x:
                x[c] = pd.to_datetime(x[c], errors="coerce")
        for c in ["ordered_quantity", "received_quantity", "unit_cost", "total_amount"]:
            if c not in x:
                x[c] = 0
            x[c] = pd.to_numeric(x[c], errors="coerce").fillna(0.0)

        required = {"purchase_order_id", "supplier_id", "order_date"}
        if not required.issubset(x.columns):
            return pd.DataFrame()

        agg = (x.groupby("purchase_order_id", as_index=False)
               .agg(
                   business_id=("business_id", "first"),
                   supplier_id=("supplier_id", "first"),
                   supplier_name=("supplier_name", "first"),
                   order_date=("order_date", "first"),
                   expected_delivery_date=("expected_delivery_date", "first"),
                   actual_delivery_date=("actual_delivery_date", "first"),
                   status=("status", "first"),
                   total_amount=("total_amount", "first"),
                   item_count=("inventory_id", "nunique"),
                   total_quantity=("ordered_quantity", "sum"),
               ))
        agg["lead_time_days"] = (agg["actual_delivery_date"] - agg["order_date"]).dt.days
        agg["expected_lead_days"] = (agg["expected_delivery_date"] - agg["order_date"]).dt.days
        agg["month"] = agg["order_date"].dt.month
        agg["day_of_week"] = agg["order_date"].dt.dayofweek
        agg["status"] = agg["status"].astype(str).str.upper()
        return agg

    def _completed(self, raw: pd.DataFrame) -> pd.DataFrame:
        orders = self._orders(raw)
        if orders.empty:
            return orders
        out = orders[
            orders["actual_delivery_date"].notna()
            & orders["status"].isin(["RECEIVED", "COMPLETED", "CLOSED"])
            & orders["lead_time_days"].between(0, self.MAX_VALID_LEAD_DAYS)
        ].copy()
        return out.sort_values(["order_date", "purchase_order_id"]).reset_index(drop=True)

    @staticmethod
    def _confidence(sample_count: int, variability: float, baseline: float, trained: bool) -> float:
        count_score = min(1.0, sample_count / (12 if trained else 8))
        variability_penalty = min(0.35, variability / max(baseline, 1.0) * 0.25)
        base = 0.58 if trained else 0.42
        return round(max(0.2, min(0.92, base + 0.35 * count_score - variability_penalty)), 4)

    def _train_model(self, completed: pd.DataFrame):
        if len(completed) < self.MIN_MODEL_ORDERS:
            return None, {}
        feature_cols = ["supplier_id", "total_amount", "item_count", "total_quantity", "month", "day_of_week", "expected_lead_days"]
        train = completed[feature_cols + ["lead_time_days"]].copy()
        train["supplier_id"] = train["supplier_id"].astype(str)
        business_median = float(train["lead_time_days"].median())
        train["expected_lead_days"] = pd.to_numeric(train["expected_lead_days"], errors="coerce").fillna(business_median)
        split = max(1, int(len(train) * 0.8))
        if split >= len(train):
            split = len(train) - 1
        tr, te = train.iloc[:split], train.iloc[split:]
        categorical = ["supplier_id"]
        numeric = [c for c in feature_cols if c not in categorical]
        preprocess = ColumnTransformer([
            ("cat", OneHotEncoder(handle_unknown="ignore"), categorical),
            ("num", "passthrough", numeric),
        ])
        model = Pipeline([
            ("preprocess", preprocess),
            ("model", RandomForestRegressor(
                n_estimators=250,
                random_state=42,
                min_samples_leaf=2,
                n_jobs=-1,
            )),
        ])
        model.fit(tr[feature_cols], tr["lead_time_days"])
        pred = model.predict(te[feature_cols])
        metrics = {
            "mae_days": round(float(mean_absolute_error(te["lead_time_days"], pred)), 4),
            "rmse_days": round(float(sqrt(mean_squared_error(te["lead_time_days"], pred))), 4),
            "r2": round(float(r2_score(te["lead_time_days"], pred)), 4) if len(te) > 1 else None,
            "training_orders": int(len(tr)),
            "test_orders": int(len(te)),
        }
        model.fit(train[feature_cols], train["lead_time_days"])
        return model, metrics

    def _predict(self, completed: pd.DataFrame, *, supplier_id: int, order_quantity: float | None, order_value: float | None) -> LeadTimePrediction:
        supplier = completed[completed["supplier_id"] == int(supplier_id)].copy() if not completed.empty else pd.DataFrame()
        business_days = completed["lead_time_days"].astype(float).tolist() if not completed.empty else []
        supplier_days = supplier["lead_time_days"].astype(float).tolist() if not supplier.empty else []
        fallback = float(median(business_days)) if business_days else 7.0
        supplier_baseline = float(median(supplier_days)) if supplier_days else fallback
        uncertainty = float(np.std(supplier_days, ddof=1)) if len(supplier_days) >= 2 else (float(np.std(business_days, ddof=1)) if len(business_days) >= 2 else 2.0)

        model, metrics = self._train_model(completed)
        if model is not None and len(supplier) >= self.MIN_SUPPLIER_ORDERS:
            recent = supplier.iloc[-1]
            expected = supplier["expected_lead_days"].dropna()
            expected_lead = float(expected.median()) if len(expected) else supplier_baseline
            frame = pd.DataFrame([{
                "supplier_id": str(supplier_id),
                "total_amount": float(order_value if order_value is not None else supplier["total_amount"].median()),
                "item_count": float(recent.get("item_count") or 1),
                "total_quantity": float(order_quantity if order_quantity is not None else supplier["total_quantity"].median()),
                "month": int(pd.Timestamp.today().month),
                "day_of_week": int(pd.Timestamp.today().dayofweek),
                "expected_lead_days": expected_lead,
            }])
            value = max(1.0, float(model.predict(frame)[0]))
            return LeadTimePrediction(
                days=round(value, 2), uncertainty=round(max(0.5, uncertainty), 2),
                confidence=self._confidence(len(supplier), uncertainty, supplier_baseline, True),
                method="TRAINED_RANDOM_FOREST", sample_count=len(supplier), metrics=metrics,
            )

        if len(supplier_days) >= self.MIN_SUPPLIER_ORDERS:
            return LeadTimePrediction(
                days=round(max(1.0, supplier_baseline), 2), uncertainty=round(max(0.5, uncertainty), 2),
                confidence=self._confidence(len(supplier_days), uncertainty, supplier_baseline, False),
                method="SUPPLIER_MEDIAN_FALLBACK", sample_count=len(supplier_days), metrics={},
            )
        if business_days:
            return LeadTimePrediction(
                days=round(max(1.0, fallback), 2), uncertainty=round(max(1.0, uncertainty), 2),
                confidence=self._confidence(len(business_days), uncertainty, fallback, False) * 0.85,
                method="BUSINESS_MEDIAN_FALLBACK", sample_count=len(business_days), metrics={},
            )
        return LeadTimePrediction(days=7.0, uncertainty=2.0, confidence=0.25, method="DEFAULT_7_DAY_POLICY", sample_count=0, metrics={})

    def predict_supplier(self, db, *, business_id: int, supplier_id: int, inventory_id: int | None = None, order_quantity: float | None = None, order_value: float | None = None, history_days: int = 1095):
        raw = self.adapter.get_purchase_orders(db, business_id, days=history_days)
        completed = self._completed(raw)
        pred = self._predict(completed, supplier_id=supplier_id, order_quantity=order_quantity, order_value=order_value)
        supplier_name = None
        if raw is not None and not raw.empty and "supplier_id" in raw:
            rows = raw[raw["supplier_id"] == int(supplier_id)]
            if not rows.empty:
                supplier_name = rows.iloc[-1].get("supplier_name")
        return {
            "available": True,
            "business_id": business_id,
            "supplier_id": int(supplier_id),
            "supplier_name": supplier_name,
            "inventory_id": inventory_id,
            "predicted_lead_time_days": pred.days,
            "lead_time_uncertainty_days": pred.uncertainty,
            "confidence": pred.confidence,
            "method": pred.method,
            "supplier_completed_order_count": pred.sample_count,
            "business_completed_order_count": int(len(completed)),
            "metrics": pred.metrics,
            "model_name": "SMEGROW Supplier Lead-Time Prediction",
            "model_version": "1.0",
            "algorithm": "RANDOM_FOREST_WITH_ROBUST_FALLBACKS",
        }

    def predict_for_inventory(self, db, *, business_id: int, inventory_id: int, history_days: int = 1095):
        raw = self.adapter.get_purchase_orders(db, business_id, days=history_days)
        if raw is None or raw.empty or "inventory_id" not in raw:
            result = self.predict_supplier(db, business_id=business_id, supplier_id=-1, inventory_id=inventory_id, history_days=history_days)
            result["supplier_id"] = None
            result["supplier_name"] = None
            return result
        rows = raw[pd.to_numeric(raw["inventory_id"], errors="coerce") == int(inventory_id)].copy()
        if rows.empty:
            completed = self._completed(raw)
            fallback = self._predict(completed, supplier_id=-1, order_quantity=None, order_value=None)
            return {
                "available": True, "business_id": business_id, "supplier_id": None, "supplier_name": None,
                "inventory_id": inventory_id, "predicted_lead_time_days": fallback.days,
                "lead_time_uncertainty_days": fallback.uncertainty, "confidence": fallback.confidence,
                "method": "NO_ITEM_SUPPLIER_HISTORY_" + fallback.method,
                "supplier_completed_order_count": 0, "business_completed_order_count": int(len(completed)),
                "metrics": fallback.metrics, "model_name": "SMEGROW Supplier Lead-Time Prediction",
                "model_version": "1.0", "algorithm": "RANDOM_FOREST_WITH_ROBUST_FALLBACKS",
            }
        rows["order_date"] = pd.to_datetime(rows["order_date"], errors="coerce")
        rows = rows.sort_values("order_date")
        latest = rows.iloc[-1]
        supplier_id = int(latest["supplier_id"])
        return self.predict_supplier(db, business_id=business_id, supplier_id=supplier_id, inventory_id=inventory_id, history_days=history_days)

    def predict_business(self, db, *, business_id: int, supplier_id: int | None = None, inventory_id: int | None = None, max_suppliers: int = 25, history_days: int = 1095):
        if inventory_id is not None:
            return self.predict_for_inventory(db, business_id=business_id, inventory_id=inventory_id, history_days=history_days)
        if supplier_id is not None:
            return self.predict_supplier(db, business_id=business_id, supplier_id=supplier_id, history_days=history_days)
        raw = self.adapter.get_purchase_orders(db, business_id, days=history_days)
        if raw is None or raw.empty:
            return {"available": False, "business_id": business_id, "reason": "No supplier purchase-order history is available.", "suppliers": []}
        suppliers = (raw[["supplier_id", "supplier_name"]].drop_duplicates().head(int(max_suppliers)))
        results = [self.predict_supplier(db, business_id=business_id, supplier_id=int(r.supplier_id), history_days=history_days) for r in suppliers.itertuples(index=False)]
        confidence = sum(float(x.get("confidence") or 0) for x in results) / len(results) if results else 0.0
        return {
            "available": bool(results), "business_id": business_id, "suppliers": results,
            "supplier_count": len(results), "confidence": round(confidence, 4),
            "model_name": "SMEGROW Supplier Lead-Time Prediction", "model_version": "1.0",
            "algorithm": "RANDOM_FOREST_WITH_ROBUST_FALLBACKS",
        }
