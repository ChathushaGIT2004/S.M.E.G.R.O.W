from datetime import date
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.models.inventory import Inventory
from app.models.stock_movement import StockMovement
from app.models.supplier import Supplier
from app.models.sales_document import SalesDocument
from app.models.item import SalesDocumentLine


class StockMovementRepository:
    def get_inventory(self, db: Session, *, inventory_id: int, business_id: int, lock: bool = False) -> Inventory | None:
        stmt = select(Inventory).where(Inventory.inventory_id == inventory_id, Inventory.business_id == business_id)
        if lock: stmt = stmt.with_for_update()
        return db.scalar(stmt)

    def get_supplier(self, db: Session, *, supplier_id: int, business_id: int) -> Supplier | None:
        return db.scalar(select(Supplier).where(Supplier.supplier_id == supplier_id, Supplier.business_id == business_id, Supplier.status == "ACTIVE"))

    def get_for_business(self, db: Session, *, movement_id: int, business_id: int) -> StockMovement | None:
        return db.scalar(select(StockMovement).join(Inventory, StockMovement.inventory_id == Inventory.inventory_id).where(StockMovement.movement_id == movement_id, Inventory.business_id == business_id))

    def list_for_business(self, db: Session, *, business_id: int, skip: int, limit: int, inventory_id: int | None, movement_type: str | None) -> list[StockMovement]:
        stmt = select(StockMovement).join(Inventory, StockMovement.inventory_id == Inventory.inventory_id).where(Inventory.business_id == business_id)
        if inventory_id is not None: stmt = stmt.where(StockMovement.inventory_id == inventory_id)
        if movement_type: stmt = stmt.where(StockMovement.movement_type == movement_type.upper())
        return list(db.scalars(stmt.order_by(StockMovement.movement_id.desc()).offset(skip).limit(limit)).all())

    def recent_sales_for_inventory(self, db: Session, *, inventory_id: int, business_id: int, since: date):
        stmt = (
            select(SalesDocumentLine.unit_price, SalesDocument.document_date)
            .join(SalesDocument, SalesDocument.document_id == SalesDocumentLine.document_id)
            .where(
                SalesDocumentLine.inventory_id == inventory_id,
                SalesDocument.business_id == business_id,
                SalesDocument.document_type == "INVOICE",
                SalesDocument.document_status.notin_(["DRAFT", "CANCELLED"]),
                SalesDocument.document_date >= since,
                SalesDocumentLine.unit_price > 0,
            )
        )
        return list(db.execute(stmt).all())

    def peer_inventory_candidates(self, db: Session, *, inventory_type: str, business_id: int):
        stmt = select(Inventory.inventory_id, Inventory.business_id, Inventory.name).where(
            Inventory.business_id != business_id,
            Inventory.inventory_type == inventory_type,
            Inventory.status == "ACTIVE",
        )
        return list(db.execute(stmt).all())

    def recent_peer_sales(self, db: Session, *, inventory_ids: list[int], business_id: int, since: date):
        if not inventory_ids:
            return []
        stmt = (
            select(
                SalesDocumentLine.inventory_id,
                SalesDocumentLine.unit_price,
                SalesDocument.document_date,
                SalesDocument.business_id,
            )
            .join(SalesDocument, SalesDocument.document_id == SalesDocumentLine.document_id)
            .where(
                SalesDocumentLine.inventory_id.in_(inventory_ids),
                SalesDocument.business_id != business_id,
                SalesDocument.document_type == "INVOICE",
                SalesDocument.document_status.notin_(["DRAFT", "CANCELLED"]),
                SalesDocument.document_date >= since,
                SalesDocumentLine.unit_price > 0,
            )
        )
        return list(db.execute(stmt).all())

    def count_for_business(self, db: Session, *, business_id: int, inventory_id: int | None, movement_type: str | None) -> int:
        stmt = select(func.count()).select_from(StockMovement).join(Inventory, StockMovement.inventory_id == Inventory.inventory_id).where(Inventory.business_id == business_id)
        if inventory_id is not None: stmt = stmt.where(StockMovement.inventory_id == inventory_id)
        if movement_type: stmt = stmt.where(StockMovement.movement_type == movement_type.upper())
        return int(db.scalar(stmt) or 0)

repository = StockMovementRepository()
