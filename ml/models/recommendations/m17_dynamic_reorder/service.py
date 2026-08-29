from __future__ import annotations

import math
from statistics import NormalDist

import pandas as pd

from ml.models.forecasting.m08_demand_forecast.service import DemandForecastService
from ml.models.supply_chain.m16_supplier_lead_time.service import SupplierLeadTimeService
from ml.models.business_intelligence.m18_inventory_movement.service import InventoryMovementService


class DynamicReorderService:
    """M17 - dynamic reorder-point and order-quantity recommendation engine."""

    def __init__(self, adapter=None, demand_service=None, lead_time_service=None, movement_service=None):
        if adapter is None:
            from ml.core.backend_client import SMEGROWDataAdapter
            adapter = SMEGROWDataAdapter()
        self.adapter = adapter
        self.demand = demand_service or DemandForecastService(adapter=adapter)
        self.lead_time = lead_time_service or SupplierLeadTimeService(adapter=adapter)
        self.movement = movement_service or InventoryMovementService(adapter=adapter)

    def _demand_std(self, db, business_id: int, inventory_id: int, days: int = 90) -> float:
        d = self.adapter.get_product_daily_demand(db, business_id, inventory_id, days=days)
        if d is None or d.empty:
            return 0.0
        x = d.copy()
        x["date"] = pd.to_datetime(x["date"], errors="coerce", utc=True)
        x = x.dropna(subset=["date"])
        if x.empty:
            return 0.0
        idx = pd.date_range(
            x["date"].min().normalize(),
            x["date"].max().normalize(),
            freq="D",
        )
        s = x.set_index(x["date"].dt.normalize())["daily_quantity"].groupby(level=0).sum().reindex(idx, fill_value=0.0)
        return float(pd.to_numeric(s, errors="coerce").fillna(0).std(ddof=0))

    def recommend(self, db, *, business_id: int, horizon_days: int = 30, service_level: float = 0.95, inventory_id: int | None = None, max_items: int = 25):
        if not 0.80 <= float(service_level) <= 0.999:
            raise ValueError("service_level must be between 0.80 and 0.999.")
        if inventory_id is not None:
            forecasts = [self.demand.forecast_item(db, business_id=business_id, inventory_id=int(inventory_id), horizon_days=horizon_days)]
        else:
            forecasts = self.demand.forecast_business(db, business_id=business_id, horizon_days=horizon_days, max_items=max_items).get("items", [])
        movement_result = self.movement.analyze(db, business_id=business_id, lookback_days=365, inventory_id=inventory_id, max_items=max_items)
        movement_map = {int(x["inventory_id"]): x for x in movement_result.get("items", [])}
        z = float(NormalDist().inv_cdf(float(service_level)))
        results = []
        for f in forecasts:
            if not f.get("available"):
                continue
            inv = f.get("inventory") or {}
            iid = int(inv.get("inventory_id"))
            current = int(inv.get("current_stock") or 0)
            avg = float(f.get("average_daily_quantity") or 0)
            demand_conf = float(f.get("confidence") or 0)
            daily_std = self._demand_std(db, business_id, iid, days=90)
            lead = self.lead_time.predict_for_inventory(db, business_id=business_id, inventory_id=iid)
            lead_days = max(1.0, float(lead.get("predicted_lead_time_days") or 7.0))
            lead_std = max(0.0, float(lead.get("lead_time_uncertainty_days") or 0.0))
            lead_conf = float(lead.get("confidence") or 0)
            expected_lead_demand = avg * lead_days
            safety = z * math.sqrt(max(0.0, lead_days * (daily_std ** 2) + (avg ** 2) * (lead_std ** 2)))
            reorder_point = int(math.ceil(expected_lead_demand + safety))
            review_days = max(7.0, min(30.0, float(horizon_days)))
            target_stock = int(math.ceil(avg * (lead_days + review_days) + safety))
            recommended = max(0, target_stock - current)
            movement = movement_map.get(iid, {})
            movement_class = movement.get("movement_class", "NORMAL")
            adjustment = "NONE"
            if movement_class == "DEAD_STOCK":
                recommended = 0
                adjustment = "REORDER_BLOCKED_FOR_DEAD_STOCK"
            elif movement_class == "SLOW_MOVING":
                conservative_target = int(math.ceil(expected_lead_demand + safety))
                recommended = max(0, min(recommended, conservative_target - current))
                adjustment = "ORDER_QUANTITY_REDUCED_FOR_SLOW_STOCK"
            cover = current / avg if avg > 0 else None
            if movement_class == "DEAD_STOCK":
                status = "DO_NOT_REORDER"
            elif current <= expected_lead_demand:
                status = "REORDER_NOW"
            elif current <= reorder_point:
                status = "REORDER_SOON"
            elif current <= reorder_point * 1.25:
                status = "WATCH"
            else:
                status = "SAFE"
            combined_conf = 0.65 * demand_conf + 0.35 * lead_conf
            results.append({
                "inventory_id": iid, "item_name": inv.get("name"), "current_stock": current,
                "configured_reorder_level": int(inv.get("reorder_level") or 0),
                "predicted_daily_demand": round(avg, 4), "daily_demand_std": round(daily_std, 4),
                "supplier_id": lead.get("supplier_id"), "supplier_name": lead.get("supplier_name"),
                "predicted_lead_time_days": round(lead_days, 2), "lead_time_uncertainty_days": round(lead_std, 2),
                "lead_time_method": lead.get("method"), "service_level": float(service_level),
                "expected_demand_during_lead_time": round(expected_lead_demand, 3), "safety_stock": int(math.ceil(safety)),
                "dynamic_reorder_point": reorder_point, "target_stock": target_stock,
                "recommended_order_quantity": int(max(0, recommended)),
                "movement_class": movement_class, "movement_adjustment": adjustment,
                "days_of_cover": round(cover, 2) if cover is not None else None,
                "status": status, "confidence": round(combined_conf, 4),
                "estimated_purchase_cost_lkr": round(float(inv.get("cost_price") or 0) * max(0, recommended), 2) if float(inv.get("cost_price") or 0) > 0 else None,
            })
        priority = {"REORDER_NOW": 0, "REORDER_SOON": 1, "WATCH": 2, "SAFE": 3, "DO_NOT_REORDER": 4}
        results.sort(key=lambda x: (priority.get(x["status"], 9), -int(x["recommended_order_quantity"])))
        counts = {k: sum(1 for x in results if x["status"] == k) for k in ["REORDER_NOW", "REORDER_SOON", "WATCH", "SAFE", "DO_NOT_REORDER"]}
        total_qty = sum(int(x["recommended_order_quantity"]) for x in results)
        total_cost = sum(float(x.get("estimated_purchase_cost_lkr") or 0) for x in results)
        confidence = sum(float(x.get("confidence") or 0) for x in results) / len(results) if results else 0.0
        actions = []
        if counts["REORDER_NOW"]:
            actions.append(f"Place or review {counts['REORDER_NOW']} urgent replenishment order(s).")
        dead = sum(1 for x in results if x["movement_class"] == "DEAD_STOCK")
        if dead:
            actions.append(f"Do not replenish {dead} dead-stock item(s); review clearance or write-down options.")
        if not actions:
            actions.append("No urgent dynamic reorder action is indicated by the current demand and supplier lead-time signals.")
        return {
            "available": bool(results), "business_id": business_id, "horizon_days": int(horizon_days), "service_level": float(service_level),
            "recommendations": results, "status_counts": counts, "total_recommended_units": total_qty,
            "total_estimated_purchase_cost_lkr": round(total_cost, 2), "confidence": round(confidence, 4), "actions": actions,
            "model_name": "SMEGROW Dynamic Reorder Point Engine", "model_version": "1.0",
            "algorithm": "DEMAND_FORECAST_PLUS_PREDICTED_LEAD_TIME_PLUS_SERVICE_LEVEL_SAFETY_STOCK",
        }
