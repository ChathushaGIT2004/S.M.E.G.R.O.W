from sqlalchemy import Column, Integer, String, Text, Date, DateTime, Numeric, ForeignKey
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func
from app.core.base import Base


class StockMovement(Base):
    __tablename__ = "stock_movements"

    movement_id = Column(Integer, primary_key=True, index=True)
    inventory_id = Column(Integer, ForeignKey("inventories.inventory_id", ondelete="CASCADE"), nullable=False, index=True)
    movement_type = Column(String(30), nullable=False)
    source_type = Column(String(50), nullable=False)
    stock_amount = Column(Integer, nullable=False)
    available_stock = Column(Integer, nullable=False)
    unit_cost = Column(Numeric(12, 2), nullable=True)
    # Selling price attached to this particular received stock batch.
    selling_price = Column(Numeric(12, 2), nullable=True)
    # Optional wholesale price attached to this particular received stock batch.
    wholesale_price = Column(Numeric(12, 2), nullable=True)
    # Detailed landed/production cost entered when stock is received.
    cost_breakdown = Column(JSONB, nullable=True)
    total_batch_cost = Column(Numeric(14, 2), nullable=True)
    # Snapshot of the calculator result at the moment this stock batch was saved.
    pricing_snapshot = Column(JSONB, nullable=True)
    reference_type = Column(String(50), nullable=True)
    reference_id = Column(Integer, nullable=True)
    movement_date = Column(Date, nullable=False)
    supplier_id = Column(Integer, ForeignKey("suppliers.supplier_id", ondelete="SET NULL"), nullable=True)
    remarks = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    created_by = Column(Integer, ForeignKey("business_users.business_user_id", ondelete="SET NULL"), nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    updated_by = Column(Integer, ForeignKey("business_users.business_user_id", ondelete="SET NULL"), nullable=True)
