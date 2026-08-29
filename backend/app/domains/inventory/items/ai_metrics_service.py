from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.inventory import Inventory


class InventoryAIMetricsService:
    """Project latest AI inventory signals onto ``inventories``.

    ``ai_insights`` remains the historical source of truth for every run.
    These columns are only the latest planning snapshot used by normal product
    screens and query filters.

    Safety rule: this service never writes ``current_stock``. Physical stock is
    changed only by normal inventory movements/business operations.
    """

    SUPPORTED = {
        "DEMAND_FORECAST",
        "INVENTORY_MOVEMENT",
        "DYNAMIC_REORDER",
        "EVENT_AWARE_PLANNING",
    }

    @staticmethod
    def _number(value, *, digits: int | None = None):
        if value is None or value == "":
            return None
        try:
            n = float(value)
        except (TypeError, ValueError):
            return None
        return round(n, digits) if digits is not None else n

    @staticmethod
    def _integer(value):
        if value is None or value == "":
            return None
        try:
            return max(0, int(round(float(value))))
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _date(value):
        if value in (None, ""):
            return None
        if isinstance(value, date) and not isinstance(value, datetime):
            return value
        try:
            return date.fromisoformat(str(value)[:10])
        except (TypeError, ValueError):
            return None

    @classmethod
    def extract_updates(
        cls,
        prediction_type: str,
        result: dict[str, Any] | None,
    ) -> dict[int, dict[str, Any]]:
        """Return ``{inventory_id: latest-field-updates}`` without touching DB."""
        prediction_type = str(prediction_type or "").upper()
        result = result or {}
        updates: dict[int, dict[str, Any]] = {}

        def put(iid, values: dict[str, Any]):
            try:
                key = int(iid)
            except (TypeError, ValueError):
                return
            clean = {k: v for k, v in values.items() if v is not None}
            if clean:
                updates.setdefault(key, {}).update(clean)

        if prediction_type == "DEMAND_FORECAST":
            rows = result.get("items") if isinstance(result.get("items"), list) else [result]
            for row in rows:
                inv = row.get("inventory") or {}
                iid = inv.get("inventory_id") or row.get("inventory_id")
                predicted = cls._number(row.get("average_daily_quantity"), digits=4)
                if predicted is None:
                    total = cls._number(row.get("total_quantity"))
                    horizon = cls._number(row.get("horizon_days") or result.get("horizon_days"))
                    if total is not None and horizon and horizon > 0:
                        predicted = round(total / horizon, 4)
                put(iid, {
                    "predicted_daily_demand": predicted,
                    "ai_confidence": cls._number(row.get("confidence"), digits=5),
                })

        elif prediction_type == "INVENTORY_MOVEMENT":
            for row in result.get("items") or []:
                put(row.get("inventory_id"), {
                    "average_daily_demand": cls._number(row.get("avg_daily_30d"), digits=4),
                    "stock_cover_days": cls._number(row.get("stock_cover_days"), digits=2),
                    "movement_class": str(row.get("movement_class")).upper() if row.get("movement_class") else None,
                })

        elif prediction_type == "DYNAMIC_REORDER":
            for row in result.get("recommendations") or []:
                put(row.get("inventory_id"), {
                    "predicted_daily_demand": cls._number(row.get("predicted_daily_demand"), digits=4),
                    "demand_variability": cls._number(row.get("daily_demand_std"), digits=4),
                    "dynamic_reorder_level": cls._integer(row.get("dynamic_reorder_point")),
                    "safety_stock": cls._integer(row.get("safety_stock")),
                    "target_stock": cls._integer(row.get("target_stock")),
                    "recommended_order_quantity": cls._integer(row.get("recommended_order_quantity")),
                    "predicted_lead_time_days": cls._number(row.get("predicted_lead_time_days"), digits=2),
                    "stock_cover_days": cls._number(row.get("days_of_cover"), digits=2),
                    "movement_class": str(row.get("movement_class")).upper() if row.get("movement_class") else None,
                    "inventory_ai_status": str(row.get("status")).upper() if row.get("status") else None,
                    "ai_confidence": cls._number(row.get("confidence"), digits=5),
                })

        elif prediction_type == "EVENT_AWARE_PLANNING":
            for row in result.get("product_adjustments") or []:
                put(row.get("inventory_id"), {
                    "average_daily_demand": cls._number(row.get("recent_daily_demand"), digits=4),
                    "event_adjusted_daily_demand": cls._number(
                        row.get("forecast_daily_demand_during_event_period"), digits=4
                    ),
                    "dynamic_reorder_level": cls._integer(row.get("dynamic_reorder_point")),
                    "safety_stock": cls._integer(row.get("safety_stock")),
                    "event_target_stock": cls._integer(row.get("event_aware_target_stock")),
                    "event_stock_adjustment": cls._integer(row.get("additional_stock_needed")),
                    "predicted_lead_time_days": cls._number(row.get("predicted_lead_time_days"), digits=2),
                    "movement_class": str(row.get("movement_class")).upper() if row.get("movement_class") else None,
                    "inventory_ai_status": str(row.get("action")).upper() if row.get("action") else None,
                    "ai_confidence": cls._number(row.get("confidence"), digits=5),
                    "next_event_name": row.get("event_name"),
                    "next_event_date": cls._date(row.get("event_start_date")),
                    "suggested_order_date": cls._date(row.get("suggested_order_date")),
                })

        return updates

    def apply_prediction_result(
        self,
        db: Session,
        *,
        business_id: int,
        prediction_type: str,
        result: dict[str, Any] | None,
        generated_at: datetime | None = None,
    ) -> int:
        prediction_type = str(prediction_type or "").upper()
        if prediction_type not in self.SUPPORTED:
            return 0

        projected = self.extract_updates(prediction_type, result)
        if not projected:
            return 0

        rows = list(db.scalars(
            select(Inventory).where(
                Inventory.business_id == int(business_id),
                Inventory.inventory_id.in_(list(projected.keys())),
            )
        ).all())
        now = generated_at or datetime.now(timezone.utc)
        changed = 0

        for item in rows:
            values = projected.get(int(item.inventory_id)) or {}
            snapshot = dict(item.ai_metrics or {})
            snapshot["latest_source"] = prediction_type
            snapshot["latest_source_at"] = now.isoformat()
            snapshot[prediction_type] = {
                key: (value.isoformat() if isinstance(value, (date, datetime)) else value)
                for key, value in values.items()
            }

            for field, value in values.items():
                setattr(item, field, value)
            item.ai_metrics = snapshot
            item.ai_metrics_updated_at = now
            changed += 1

        # Caller commits insight + snapshot atomically.
        db.flush()
        return changed


inventory_ai_metrics_service = InventoryAIMetricsService()
