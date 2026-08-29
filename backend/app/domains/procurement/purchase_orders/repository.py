from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.inventory import Inventory
from app.models.purchase_order import SupplierPurchaseOrder, SupplierPurchaseOrderLine
from app.models.supplier import Supplier


class PurchaseOrderRepository:
    def supplier(self, db: Session, *, supplier_id: int, business_id: int) -> Supplier | None:
        return db.scalar(select(Supplier).where(
            Supplier.supplier_id == supplier_id,
            Supplier.business_id == business_id,
            Supplier.status.in_(["ACTIVE", "active"]),
        ))

    def inventory(self, db: Session, *, inventory_id: int, business_id: int, lock: bool = False) -> Inventory | None:
        stmt = select(Inventory).where(
            Inventory.inventory_id == inventory_id,
            Inventory.business_id == business_id,
            Inventory.status.in_(["ACTIVE", "active"]),
        )
        if lock:
            stmt = stmt.with_for_update()
        return db.scalar(stmt)

    def get(self, db: Session, *, purchase_order_id: int, business_id: int) -> SupplierPurchaseOrder | None:
        return db.scalar(select(SupplierPurchaseOrder).where(
            SupplierPurchaseOrder.purchase_order_id == purchase_order_id,
            SupplierPurchaseOrder.business_id == business_id,
        ))

    def lines(self, db: Session, *, purchase_order_id: int) -> list[SupplierPurchaseOrderLine]:
        return list(db.scalars(select(SupplierPurchaseOrderLine)
            .where(SupplierPurchaseOrderLine.purchase_order_id == purchase_order_id)
            .order_by(SupplierPurchaseOrderLine.line_id)).all())

    def list(self, db: Session, *, business_id: int, skip: int, limit: int, supplier_id: int | None, status: str | None):
        stmt = select(SupplierPurchaseOrder).where(SupplierPurchaseOrder.business_id == business_id)
        if supplier_id is not None:
            stmt = stmt.where(SupplierPurchaseOrder.supplier_id == supplier_id)
        if status:
            stmt = stmt.where(SupplierPurchaseOrder.status == status.upper())
        return list(db.scalars(stmt.order_by(SupplierPurchaseOrder.order_date.desc(), SupplierPurchaseOrder.purchase_order_id.desc()).offset(skip).limit(limit)).all())

    def count(self, db: Session, *, business_id: int, supplier_id: int | None, status: str | None) -> int:
        stmt = select(func.count()).select_from(SupplierPurchaseOrder).where(SupplierPurchaseOrder.business_id == business_id)
        if supplier_id is not None:
            stmt = stmt.where(SupplierPurchaseOrder.supplier_id == supplier_id)
        if status:
            stmt = stmt.where(SupplierPurchaseOrder.status == status.upper())
        return int(db.scalar(stmt) or 0)


repository = PurchaseOrderRepository()
