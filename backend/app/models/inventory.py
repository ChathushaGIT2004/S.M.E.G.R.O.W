from sqlalchemy import Column, Date, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func

from app.core.base import Base


class Inventory(Base):
    __tablename__ = "inventories"

    inventory_id = Column(Integer, primary_key=True, index=True)

    business_id = Column(
        Integer,
        ForeignKey("businesses.business_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    inventory_type = Column(String(30), nullable=False, index=True)
    name = Column(String(255), nullable=False, index=True)
    description = Column(Text, nullable=True)
    serial_number = Column(String(100), nullable=True, index=True)

    current_stock = Column(Integer, default=0, nullable=False)
    reorder_level = Column(Integer, default=0, nullable=False)

    # -----------------------------------------------------------------
    # Latest AI planning snapshot
    # -----------------------------------------------------------------
    # These fields store the latest actionable product planning values so
    # normal inventory screens do not need to parse historical ai_insights.
    # `current_stock` remains the physical recorded stock and is NEVER
    # modified automatically by AI refreshes.
    average_daily_demand = Column(Numeric(14, 4), nullable=True)
    predicted_daily_demand = Column(Numeric(14, 4), nullable=True)
    event_adjusted_daily_demand = Column(Numeric(14, 4), nullable=True)
    demand_variability = Column(Numeric(14, 4), nullable=True)

    dynamic_reorder_level = Column(Integer, nullable=True)
    safety_stock = Column(Integer, nullable=True)
    target_stock = Column(Integer, nullable=True)
    event_target_stock = Column(Integer, nullable=True)
    recommended_order_quantity = Column(Integer, nullable=True)
    event_stock_adjustment = Column(Integer, nullable=True)

    predicted_lead_time_days = Column(Numeric(10, 2), nullable=True)
    stock_cover_days = Column(Numeric(12, 2), nullable=True)
    movement_class = Column(String(30), nullable=True, index=True)
    inventory_ai_status = Column(String(40), nullable=True, index=True)
    ai_confidence = Column(Numeric(7, 5), nullable=True)

    next_event_name = Column(String(255), nullable=True)
    next_event_date = Column(Date, nullable=True)
    suggested_order_date = Column(Date, nullable=True)

    # Flexible snapshot for secondary values without widening the schema for
    # every future model output. Important operational values remain explicit.
    ai_metrics = Column(JSONB, nullable=True)
    ai_metrics_updated_at = Column(DateTime(timezone=True), nullable=True)

    # {
    #   "current": {
    #       "selling_price": 200,
    #       "cost_price": 170,
    #       "wholesale_price": 185,
    #       "currency": "LKR",
    #       "from": "2026-08-18T15:30:00+00:00"
    #   },
    #   "history": [
    #       {
    #           "selling_price": 180,
    #           "cost_price": 160,
    #           "wholesale_price": 168,
    #           "currency": "LKR",
    #           "from": "...",
    #           "to": "..."
    #       }
    #   ]
    # }
    price = Column(JSONB, nullable=True)

    # [
    #   {
    #       "url": "https://...",
    #       "alt": "Front image",
    #       "is_primary": true
    #   }
    # ]
    images = Column(JSONB, nullable=True)

    production_recipe = Column(JSONB, nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    created_by = Column(
        Integer,
        ForeignKey(
            "business_users.business_user_id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )

    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    updated_by = Column(
        Integer,
        ForeignKey(
            "business_users.business_user_id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )

    status = Column(String(50), default="ACTIVE", nullable=False, index=True)
