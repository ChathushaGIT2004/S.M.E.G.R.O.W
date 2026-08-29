from __future__ import annotations

import math
import re
from datetime import date, timedelta
from typing import Any

import pandas as pd

from ml.models.forecasting.m01_temporal_context.service import TemporalEventService
from ml.models.forecasting.m08_demand_forecast.service import DemandForecastService
from ml.models.recommendations.m17_dynamic_reorder.service import DynamicReorderService
from ml.pipelines.sales_forecast_pipeline import SalesForecastPipeline


CATEGORY_ALIASES = {
    "FOOD_GROCERIES": {"GROCERY", "FOOD", "RETAIL"},
    "CLOTHING_FOOTWEAR": {"CLOTHING", "FOOTWEAR", "RETAIL", "GIFTS"},
    "HEALTH_PERSONAL_CARE": {"HEALTH", "PERSONAL CARE", "COSMETICS", "RETAIL"},
    "HOUSEHOLD_ESSENTIALS": {"HOUSEHOLD", "RETAIL", "GROCERY"},
    "MOBILE_ELECTRONICS": {"ELECTRONICS", "MOBILE", "RETAIL"},
    "HARDWARE_CONSTRUCTION": {"HARDWARE", "CONSTRUCTION", "RETAIL"},
    "EDUCATION_STATIONERY": {"EDUCATION", "STATIONERY", "RETAIL"},
    "VEHICLE_TRANSPORT_SERVICES": {"TRANSPORT", "VEHICLE", "TRAVEL", "SERVICES"},
    "BEAUTY_GROOMING": {"BEAUTY", "COSMETICS", "PERSONAL CARE", "SERVICES"},
    "BAKERY_PREPARED_FOOD": {"BAKERY", "FOOD", "HOSPITALITY", "RETAIL"},
    "SPICE_FOOD_MANUFACTURING": {"SPICE", "FOOD", "GROCERY", "MANUFACTURING", "RETAIL"},
    "HOME_FURNITURE": {"FURNITURE", "HOUSEHOLD", "RETAIL"},
}

# Repetitive calendar context is useful inside forecasting but too noisy for a
# business-facing "what is coming" alert. These stay encoded in the temporal
# model while being hidden from the planning feed.
NOISY_EVENT_TYPES = {
    "WEEKEND_PERIOD",
    "WEEKEND_SATURDAY",
    "WEEKEND_SUNDAY",
    "MID_MONTH",
    "MONTH_END",
    "QUARTER_END",
    "YEAR_END",
    "LAST_WEEK_OF_MONTH",
    "PRE_PAYDAY_PERIOD",
    "PAYDAY_WINDOW",
}

CONFIDENCE_WEIGHT = {"HIGH": 0.9, "MEDIUM": 0.7, "LOW": 0.5}
DIRECTION_WEIGHT = {"POSITIVE": 1.0, "MIXED": 0.72, "NEGATIVE": 0.58}


def _tokens(value: str | None) -> set[str]:
    if not value:
        return set()
    return {
        re.sub(r"\s+", " ", part.strip().upper().replace("_", " "))
        for part in re.split(r"[|,;/]", str(value))
        if part and part.strip()
    }


def _date(value: Any) -> date:
    return pd.Timestamp(value).date()


class EventAwarePlanningService:
    """Upcoming-event business planning using SMEGROW's existing signals.

    The service does not blindly add stock because an event exists. It combines:
    - temporal event metadata and business-category relevance,
    - event-aware sales and product-demand forecasts,
    - current stock,
    - supplier lead time,
    - dynamic reorder/safety stock,
    - slow/dead-stock movement controls.

    Forecast models already consume the temporal context. Therefore stock targets
    are built from those forecasts instead of multiplying demand twice.
    """

    def __init__(
        self,
        adapter=None,
        temporal_service=None,
        sales_service=None,
        demand_service=None,
        reorder_service=None,
    ) -> None:
        if adapter is None:
            from ml.core.backend_client import SMEGROWDataAdapter
            adapter = SMEGROWDataAdapter()
        self.adapter = adapter
        self.temporal = temporal_service or TemporalEventService()
        self.sales = sales_service or SalesForecastPipeline(adapter=adapter, temporal=self.temporal)
        self.demand = demand_service or DemandForecastService(adapter=adapter, temporal_service=self.temporal)
        self.reorder = reorder_service or DynamicReorderService(adapter=adapter, demand_service=self.demand)

    @staticmethod
    def _category_relevance(business_category: str, affected: str | None) -> tuple[float, list[str]]:
        affected_tokens = _tokens(affected)
        if not affected_tokens or "ALL" in affected_tokens:
            return 0.82, sorted(affected_tokens or {"ALL"})
        aliases = CATEGORY_ALIASES.get(str(business_category).upper(), {str(business_category).replace("_", " ").upper()})
        overlap = {a for a in aliases if a in affected_tokens}
        if overlap:
            return 1.0, sorted(overlap)
        # Light semantic containment helps values such as FOOD MANUFACTURING vs FOOD.
        for alias in aliases:
            for target in affected_tokens:
                if alias in target or target in alias:
                    return 0.92, [target]
        return 0.0, []

    def _upcoming_events(
        self,
        *,
        business_category: str,
        reference_date: date,
        horizon_days: int,
        max_events: int,
    ) -> list[dict[str, Any]]:
        rows = self.temporal.upcoming_events(reference_date, horizon_days=horizon_days)
        ranked: list[dict[str, Any]] = []
        horizon_end = reference_date + timedelta(days=horizon_days)
        for row in rows:
            event_type = str(row.get("event_type") or "").upper()
            if event_type in NOISY_EVENT_TYPES:
                continue
            intensity = float(row.get("default_intensity") or 0.0)
            if intensity < 0.45:
                continue
            relevance, matched_categories = self._category_relevance(
                business_category, row.get("affected_business_categories")
            )
            if relevance <= 0:
                continue
            start = _date(row["start_date"])
            end = _date(row["end_date"])
            pre_days = max(0, int(row.get("pre_event_days") or 0))
            preparation_start = start - timedelta(days=pre_days)
            effective_start = max(reference_date, preparation_start)
            effective_end = min(horizon_end, end)
            if effective_end < reference_date or effective_start > horizon_end:
                continue
            direction = str(row.get("expected_direction") or "MIXED").upper()
            confidence = str(row.get("confidence") or "MEDIUM").upper()
            score = intensity * relevance * CONFIDENCE_WEIGHT.get(confidence, 0.6) * DIRECTION_WEIGHT.get(direction, 0.7)
            days_until = max(0, (start - reference_date).days)
            phase = "ACTIVE" if start <= reference_date <= end else "PREPARATION" if preparation_start <= reference_date < start else "UPCOMING"
            ranked.append({
                "event_id": row.get("event_id"),
                "event_name": row.get("event_name"),
                "event_group": row.get("event_group"),
                "event_type": event_type,
                "start_date": start.isoformat(),
                "end_date": end.isoformat(),
                "preparation_start": preparation_start.isoformat(),
                "days_until_event": days_until,
                "phase": phase,
                "impact_level": "HIGH" if score >= 0.62 else "MEDIUM" if score >= 0.38 else "LOW",
                "expected_direction": direction,
                "event_intensity": round(intensity, 3),
                "business_relevance": round(relevance, 3),
                "confidence": confidence,
                "matched_business_categories": matched_categories,
                "score": round(score, 4),
                "source_name": row.get("source_name"),
                "notes": row.get("notes"),
            })
        ranked.sort(key=lambda x: (-float(x["score"]), int(x["days_until_event"]), x["start_date"]))
        return ranked[: max(1, int(max_events))]

    @staticmethod
    def _recent_sales_baseline(daily: pd.DataFrame, days: int = 28) -> float:
        if daily is None or daily.empty or "sales_revenue" not in daily.columns:
            return 0.0
        x = daily.copy()
        vals = pd.to_numeric(x["sales_revenue"], errors="coerce").fillna(0).tail(days)
        return float(vals.mean()) if len(vals) else 0.0

    @staticmethod
    def _product_baseline(daily: pd.DataFrame, days: int = 28) -> float:
        if daily is None or daily.empty:
            return 0.0
        x = daily.copy()
        x["daily_quantity"] = pd.to_numeric(x.get("daily_quantity"), errors="coerce").fillna(0)
        vals = x["daily_quantity"].tail(days)
        return float(vals.mean()) if len(vals) else 0.0

    @staticmethod
    def _window_mean(rows: list[dict[str, Any]], key: str, start: date, end: date) -> float:
        vals = [
            float(r.get(key) or 0)
            for r in rows
            if start <= _date(r.get("date")) <= end
        ]
        return float(sum(vals) / len(vals)) if vals else 0.0

    @staticmethod
    def _window_sum(rows: list[dict[str, Any]], key: str, start: date, end: date) -> float:
        return float(sum(
            float(r.get(key) or 0)
            for r in rows
            if start <= _date(r.get("date")) <= end
        ))

    def plan(
        self,
        db,
        *,
        business_id: int,
        horizon_days: int = 60,
        reference_date: date | None = None,
        max_events: int = 5,
        max_items: int = 25,
        inventory_id: int | None = None,
    ) -> dict[str, Any]:
        if horizon_days < 7 or horizon_days > 120:
            raise ValueError("horizon_days must be between 7 and 120.")
        today = reference_date or date.today()
        profile = self.adapter.get_business_profile(db, business_id)
        category = str(profile.get("business_category") or "UNKNOWN")
        events = self._upcoming_events(
            business_category=category,
            reference_date=today,
            horizon_days=horizon_days,
            max_events=max_events,
        )
        if not events:
            return {
                "available": False,
                "business_id": business_id,
                "business_category": category,
                "reference_date": today.isoformat(),
                "horizon_days": horizon_days,
                "reason": "No notable business-relevant event or season was found in the temporal dataset for this planning window.",
                "events": [],
                "product_adjustments": [],
                "actions": ["Continue using normal demand and reorder guidance until a relevant event enters the planning window."],
                "confidence": 0.0,
                "engine_name": "SMEGROW Event-Aware Business Planning",
                "engine_version": "1.0",
            }

        # Use one horizon that reaches all selected events and keeps sales/demand
        # signals aligned with the same event windows.
        forecast_days = min(90, max(14, horizon_days))
        sales_result = self.sales.run(
            db,
            business_id=business_id,
            horizon_days=forecast_days,
            start_date=today + timedelta(days=1),
        )
        sales_final = sales_result.get("final_forecast") or {}
        sales_daily = sales_final.get("daily_forecast") or []
        recent_daily_sales = self.adapter.get_business_daily_sales(db, business_id, days=90)
        recent_sales_baseline = self._recent_sales_baseline(recent_daily_sales)

        # Annotate each event with forecast values around its preparation/event period.
        for event in events:
            start = max(today + timedelta(days=1), _date(event["preparation_start"]))
            end = min(today + timedelta(days=forecast_days), _date(event["end_date"]))
            expected_daily = self._window_mean(sales_daily, "predicted_revenue", start, end) if end >= start else 0.0
            change = None
            if recent_sales_baseline > 0 and expected_daily > 0:
                change = ((expected_daily / recent_sales_baseline) - 1.0) * 100.0
                change = max(-60.0, min(120.0, change))
            event["recent_daily_sales_baseline_lkr"] = round(recent_sales_baseline, 2) if recent_sales_baseline > 0 else None
            event["forecast_daily_sales_during_period_lkr"] = round(expected_daily, 2) if expected_daily > 0 else None
            event["expected_sales_change_percent"] = round(change, 1) if change is not None else None

        # The strongest relevant positive/mixed event drives stock-preparation detail.
        stock_events = [e for e in events if e["expected_direction"] != "NEGATIVE"]
        primary_event = stock_events[0] if stock_events else events[0]
        primary_start = _date(primary_event["start_date"])
        primary_window_start = max(today + timedelta(days=1), _date(primary_event["preparation_start"]))
        primary_end = min(today + timedelta(days=forecast_days), _date(primary_event["end_date"]))

        demand_result = self.demand.forecast_business(
            db,
            business_id=business_id,
            horizon_days=forecast_days,
            start_date=today + timedelta(days=1),
            max_items=max_items,
        ) if inventory_id is None else {
            "items": [self.demand.forecast_item(
                db,
                business_id=business_id,
                inventory_id=int(inventory_id),
                horizon_days=forecast_days,
                start_date=today + timedelta(days=1),
            )]
        }
        demand_items = demand_result.get("items", [])

        reorder_result = self.reorder.recommend(
            db,
            business_id=business_id,
            horizon_days=min(90, max(30, forecast_days)),
            service_level=0.95,
            inventory_id=inventory_id,
            max_items=max_items,
        )
        reorder_map = {
            int(x.get("inventory_id")): x
            for x in reorder_result.get("recommendations", [])
            if x.get("inventory_id") is not None
        }

        adjustments: list[dict[str, Any]] = []
        for item in demand_items:
            if not item.get("available"):
                continue
            inv = item.get("inventory") or {}
            iid = int(inv.get("inventory_id"))
            r = reorder_map.get(iid, {})
            movement_class = str(r.get("movement_class") or "NORMAL").upper()
            current = int(inv.get("current_stock") or 0)
            daily_rows = item.get("daily_forecast") or []
            event_qty = self._window_sum(daily_rows, "predicted_quantity", primary_window_start, primary_end) if primary_end >= primary_window_start else 0.0
            hist = self.adapter.get_product_daily_demand(db, business_id, iid, days=90)
            baseline_daily = self._product_baseline(hist)
            event_daily = self._window_mean(daily_rows, "predicted_quantity", primary_window_start, primary_end) if primary_end >= primary_window_start else 0.0
            demand_change = None
            if baseline_daily > 0 and event_daily > 0:
                demand_change = ((event_daily / baseline_daily) - 1.0) * 100.0
                demand_change = max(-80.0, min(200.0, demand_change))

            dynamic_target = int(r.get("target_stock") or 0)
            safety = int(r.get("safety_stock") or 0)
            # Forecasts already contain event context. Use the event-window demand
            # to make the required stock explicit without applying a second uplift.
            event_target = int(math.ceil(max(0.0, event_qty) + max(0, safety)))
            adjusted_target = max(dynamic_target, event_target)
            additional = max(0, adjusted_target - current)

            if primary_event["expected_direction"] == "NEGATIVE":
                additional = 0
                action = "HOLD_OR_REDUCE"
                rationale = "The upcoming period is not expected to support higher demand, so additional seasonal stock is not recommended."
            elif movement_class == "DEAD_STOCK":
                additional = 0
                action = "DO_NOT_INCREASE"
                rationale = "This product is currently dead stock. Do not increase it simply because an event is approaching."
            elif movement_class == "SLOW_MOVING":
                capped = int(r.get("recommended_order_quantity") or 0)
                additional = min(additional, max(0, capped))
                action = "MONITOR" if additional == 0 else "LIMITED_INCREASE"
                rationale = "The product is slow-moving, so any event preparation should remain conservative."
            elif additional > 0:
                action = "INCREASE_STOCK"
                rationale = "Current stock is below the event-aware target derived from forecast demand, lead time and safety stock."
            else:
                action = "NO_INCREASE_NEEDED"
                rationale = "Current stock is already sufficient for the expected event-period demand and safety stock."

            lead_days = float(r.get("predicted_lead_time_days") or 7.0)
            order_by = primary_start - timedelta(days=max(1, int(math.ceil(lead_days))))
            if order_by < today:
                order_by = today
            conf = 0.55 * float(item.get("confidence") or 0.5) + 0.25 * float(r.get("confidence") or 0.5) + 0.20 * CONFIDENCE_WEIGHT.get(primary_event["confidence"], 0.6)
            adjustments.append({
                "inventory_id": iid,
                "item_name": inv.get("name"),
                "event_id": primary_event["event_id"],
                "event_name": primary_event["event_name"],
                "event_start_date": primary_event["start_date"],
                "current_stock": current,
                "movement_class": movement_class,
                "recent_daily_demand": round(baseline_daily, 3),
                "forecast_daily_demand_during_event_period": round(event_daily, 3) if event_daily > 0 else None,
                "expected_demand_change_percent": round(demand_change, 1) if demand_change is not None else None,
                "forecast_event_window_units": round(event_qty, 2),
                "dynamic_reorder_point": int(r.get("dynamic_reorder_point") or inv.get("reorder_level") or 0),
                "safety_stock": safety,
                "event_aware_target_stock": adjusted_target,
                "additional_stock_needed": int(additional),
                "suggested_order_date": order_by.isoformat(),
                "predicted_lead_time_days": round(lead_days, 1),
                "action": action,
                "rationale": rationale,
                "confidence": round(max(0.0, min(1.0, conf)), 4),
                "estimated_purchase_cost_lkr": round(float(inv.get("cost_price") or 0) * int(additional), 2) if float(inv.get("cost_price") or 0) > 0 else None,
            })

        priority = {
            "INCREASE_STOCK": 0,
            "LIMITED_INCREASE": 1,
            "MONITOR": 2,
            "NO_INCREASE_NEEDED": 3,
            "HOLD_OR_REDUCE": 4,
            "DO_NOT_INCREASE": 5,
        }
        adjustments.sort(key=lambda x: (priority.get(x["action"], 9), -int(x["additional_stock_needed"])))
        needs_increase = [x for x in adjustments if x["additional_stock_needed"] > 0]
        do_not_increase = [x for x in adjustments if x["action"] in {"DO_NOT_INCREASE", "HOLD_OR_REDUCE"}]
        total_units = sum(int(x["additional_stock_needed"]) for x in needs_increase)
        total_cost = sum(float(x.get("estimated_purchase_cost_lkr") or 0) for x in needs_increase)

        actions: list[str] = []
        if needs_increase:
            actions.append(
                f"Prepare {len(needs_increase)} product(s) before {primary_event['event_name']}; the current plan suggests {total_units} additional unit(s) in total."
            )
        if do_not_increase:
            actions.append(
                f"Do not automatically increase {len(do_not_increase)} product(s); current movement or the expected event direction does not justify extra stock."
            )
        if not actions:
            actions.append(
                f"Current stock is broadly sufficient for {primary_event['event_name']}; keep monitoring sales as the event gets closer."
            )

        confidence_values = [float(x["confidence"]) for x in adjustments]
        if events:
            confidence_values.extend(CONFIDENCE_WEIGHT.get(e["confidence"], 0.6) for e in events)
        confidence = sum(confidence_values) / len(confidence_values) if confidence_values else 0.5

        return {
            "available": True,
            "business_id": business_id,
            "business_name": profile.get("business_name"),
            "business_category": category,
            "reference_date": today.isoformat(),
            "horizon_days": horizon_days,
            "primary_event": primary_event,
            "events": events,
            "sales_outlook": {
                "forecast_available": bool(sales_final.get("available")),
                "forecast_horizon_days": forecast_days,
                "total_forecast_lkr": sales_final.get("total_forecast"),
                "average_daily_forecast_lkr": sales_final.get("average_daily_forecast"),
                "recent_daily_sales_baseline_lkr": round(recent_sales_baseline, 2) if recent_sales_baseline > 0 else None,
                "confidence": sales_final.get("confidence"),
            },
            "product_adjustments": adjustments,
            "products_needing_increase": len(needs_increase),
            "products_not_to_increase": len(do_not_increase),
            "total_additional_units": total_units,
            "total_estimated_purchase_cost_lkr": round(total_cost, 2),
            "actions": actions,
            "confidence": round(max(0.0, min(1.0, confidence)), 4),
            "engine_name": "SMEGROW Event-Aware Business Planning",
            "engine_version": "1.0",
            "algorithm": "TEMPORAL_EVENT_CONTEXT_PLUS_EVENT_AWARE_FORECAST_PLUS_LEAD_TIME_PLUS_DYNAMIC_REORDER_PLUS_MOVEMENT_GUARDRAILS",
            "note": "Expected sales/demand changes compare forecasts around the event period with recent business averages; they are planning estimates, not guaranteed causal effects.",
        }
