from datetime import date

from app.domains.inventory.items.ai_metrics_service import InventoryAIMetricsService


def test_dynamic_reorder_projects_queryable_product_fields():
    updates = InventoryAIMetricsService.extract_updates(
        "DYNAMIC_REORDER",
        {
            "recommendations": [
                {
                    "inventory_id": 42,
                    "predicted_daily_demand": 3.25,
                    "daily_demand_std": 1.1,
                    "dynamic_reorder_point": 18,
                    "safety_stock": 5,
                    "target_stock": 36,
                    "recommended_order_quantity": 12,
                    "predicted_lead_time_days": 4.5,
                    "days_of_cover": 8.2,
                    "movement_class": "FAST_MOVING",
                    "status": "REORDER_SOON",
                    "confidence": 0.83,
                }
            ]
        },
    )
    row = updates[42]
    assert row["predicted_daily_demand"] == 3.25
    assert row["dynamic_reorder_level"] == 18
    assert row["safety_stock"] == 5
    assert row["target_stock"] == 36
    assert row["recommended_order_quantity"] == 12
    assert row["stock_cover_days"] == 8.2
    assert row["inventory_ai_status"] == "REORDER_SOON"
    assert "current_stock" not in row


def test_event_planning_projects_event_demand_and_stock_adjustment():
    updates = InventoryAIMetricsService.extract_updates(
        "EVENT_AWARE_PLANNING",
        {
            "product_adjustments": [
                {
                    "inventory_id": 7,
                    "recent_daily_demand": 2.0,
                    "forecast_daily_demand_during_event_period": 3.8,
                    "dynamic_reorder_point": 15,
                    "safety_stock": 4,
                    "event_aware_target_stock": 44,
                    "additional_stock_needed": 19,
                    "predicted_lead_time_days": 6,
                    "movement_class": "NORMAL",
                    "action": "INCREASE_STOCK",
                    "confidence": 0.79,
                    "event_name": "Sinhala & Tamil New Year",
                    "event_start_date": "2027-04-13",
                    "suggested_order_date": "2027-04-07",
                }
            ]
        },
    )
    row = updates[7]
    assert row["average_daily_demand"] == 2.0
    assert row["event_adjusted_daily_demand"] == 3.8
    assert row["event_target_stock"] == 44
    assert row["event_stock_adjustment"] == 19
    assert row["next_event_name"] == "Sinhala & Tamil New Year"
    assert row["next_event_date"] == date(2027, 4, 13)
    assert row["suggested_order_date"] == date(2027, 4, 7)
    assert "current_stock" not in row


def test_inventory_movement_projects_observed_daily_demand_and_cover():
    updates = InventoryAIMetricsService.extract_updates(
        "INVENTORY_MOVEMENT",
        {
            "items": [
                {
                    "inventory_id": 10,
                    "avg_daily_30d": 1.75,
                    "stock_cover_days": 14.3,
                    "movement_class": "NORMAL",
                }
            ]
        },
    )
    assert updates[10] == {
        "average_daily_demand": 1.75,
        "stock_cover_days": 14.3,
        "movement_class": "NORMAL",
    }


def test_inventory_model_contains_persisted_planning_snapshot_columns():
    from app.models.inventory import Inventory

    for field in (
        "average_daily_demand",
        "predicted_daily_demand",
        "event_adjusted_daily_demand",
        "dynamic_reorder_level",
        "safety_stock",
        "target_stock",
        "event_target_stock",
        "recommended_order_quantity",
        "event_stock_adjustment",
        "predicted_lead_time_days",
        "stock_cover_days",
        "movement_class",
        "inventory_ai_status",
        "next_event_name",
        "next_event_date",
        "suggested_order_date",
        "ai_metrics_updated_at",
    ):
        assert hasattr(Inventory, field)
