from __future__ import annotations

from datetime import date, timedelta

import pandas as pd

from ml.models.recommendations.event_aware_planning.service import EventAwarePlanningService


TODAY = date(2026, 8, 24)


class Adapter:
    def get_business_profile(self, db, business_id):
        return {"business_id": business_id, "business_name": "Demo Grocery", "business_category": "FOOD_GROCERIES"}

    def get_business_daily_sales(self, db, business_id, days=90):
        dates = pd.date_range(TODAY - timedelta(days=27), TODAY, freq="D")
        return pd.DataFrame({"date": dates, "sales_revenue": [1000.0] * len(dates)})

    def get_product_daily_demand(self, db, business_id, inventory_id, days=90):
        dates = pd.date_range(TODAY - timedelta(days=27), TODAY, freq="D")
        return pd.DataFrame({"date": dates, "daily_quantity": [2.0] * len(dates), "invoice_count": [1] * len(dates)})


class Temporal:
    def upcoming_events(self, reference_date, horizon_days=60):
        return [{
            "event_id": "E1",
            "event_name": "Festival Shopping Period",
            "event_group": "FESTIVAL",
            "event_type": "FESTIVAL_SHOPPING",
            "start_date": TODAY + timedelta(days=10),
            "end_date": TODAY + timedelta(days=12),
            "pre_event_days": 5,
            "post_event_days": 2,
            "default_intensity": 0.8,
            "expected_direction": "POSITIVE",
            "affected_business_categories": "Grocery|Food|Retail",
            "confidence": "HIGH",
            "source_name": "test",
            "notes": "test event",
        }]


class Sales:
    def run(self, db, **kwargs):
        start = TODAY + timedelta(days=1)
        daily = [{"date": (start + timedelta(days=i)).isoformat(), "predicted_revenue": 1250.0} for i in range(kwargs["horizon_days"])]
        return {"final_forecast": {"available": True, "daily_forecast": daily, "total_forecast": sum(x["predicted_revenue"] for x in daily), "average_daily_forecast": 1250.0, "confidence": 0.8}}


class Demand:
    def forecast_business(self, db, **kwargs):
        start = TODAY + timedelta(days=1)
        daily = [{"date": (start + timedelta(days=i)).isoformat(), "predicted_quantity": 3.0} for i in range(kwargs["horizon_days"])]
        return {"items": [{"available": True, "inventory": {"inventory_id": 101, "name": "Rice", "current_stock": 5, "reorder_level": 4, "cost_price": 100.0}, "daily_forecast": daily, "confidence": 0.8}]}

    def forecast_item(self, db, **kwargs):
        return self.forecast_business(db, **kwargs)["items"][0]


class Reorder:
    movement_class = "NORMAL"

    def recommend(self, db, **kwargs):
        return {"recommendations": [{
            "inventory_id": 101,
            "movement_class": self.movement_class,
            "target_stock": 20,
            "safety_stock": 5,
            "dynamic_reorder_point": 10,
            "recommended_order_quantity": 15 if self.movement_class == "NORMAL" else 0,
            "predicted_lead_time_days": 4,
            "confidence": 0.8,
        }]}


def build(reorder=None):
    return EventAwarePlanningService(
        adapter=Adapter(),
        temporal_service=Temporal(),
        sales_service=Sales(),
        demand_service=Demand(),
        reorder_service=reorder or Reorder(),
    )


def test_event_planning_increases_stock_when_event_demand_exceeds_stock():
    result = build().plan(None, business_id=1, horizon_days=30, max_events=3, max_items=10, reference_date=TODAY)
    assert result["available"] is True
    assert result["primary_event"]["event_name"] == "Festival Shopping Period"
    item = result["product_adjustments"][0]
    assert item["action"] == "INCREASE_STOCK"
    assert item["additional_stock_needed"] > 0
    assert item["event_aware_target_stock"] > item["current_stock"]
    assert result["products_needing_increase"] == 1


def test_event_planning_does_not_increase_dead_stock():
    r = Reorder()
    r.movement_class = "DEAD_STOCK"
    result = build(r).plan(None, business_id=1, horizon_days=30, max_events=3, max_items=10, reference_date=TODAY)
    item = result["product_adjustments"][0]
    assert item["action"] == "DO_NOT_INCREASE"
    assert item["additional_stock_needed"] == 0
    assert result["products_not_to_increase"] == 1
