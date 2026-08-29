from sqlalchemy import Column, Date, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.sql import func

from app.core.base import Base


class SupplierPurchaseOrder(Base):
    __tablename__ = "supplier_purchase_orders"

    purchase_order_id = Column(Integer, primary_key=True, index=True)
    business_id = Column(Integer, ForeignKey("businesses.business_id", ondelete="CASCADE"), nullable=False, index=True)
    supplier_id = Column(Integer, ForeignKey("suppliers.supplier_id", ondelete="RESTRICT"), nullable=False, index=True)
    order_date = Column(Date, nullable=False, index=True)
    expected_delivery_date = Column(Date, nullable=True, index=True)
    actual_delivery_date = Column(Date, nullable=True, index=True)
    status = Column(String(30), default="ORDERED", nullable=False, index=True)
    total_amount = Column(Numeric(15, 2), default=0, nullable=False)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    created_by = Column(Integer, ForeignKey("business_users.business_user_id", ondelete="SET NULL"), nullable=True, index=True)
    updated_by = Column(Integer, ForeignKey("business_users.business_user_id", ondelete="SET NULL"), nullable=True, index=True)


class SupplierPurchaseOrderLine(Base):
    __tablename__ = "supplier_purchase_order_lines"

    line_id = Column(Integer, primary_key=True, index=True)
    purchase_order_id = Column(Integer, ForeignKey("supplier_purchase_orders.purchase_order_id", ondelete="CASCADE"), nullable=False, index=True)
    inventory_id = Column(Integer, ForeignKey("inventories.inventory_id", ondelete="RESTRICT"), nullable=False, index=True)
    ordered_quantity = Column(Integer, nullable=False)
    received_quantity = Column(Integer, default=0, nullable=False)
    unit_cost = Column(Numeric(15, 2), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
