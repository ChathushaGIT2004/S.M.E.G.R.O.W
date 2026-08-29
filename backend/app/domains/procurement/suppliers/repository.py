from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from app.models.supplier import Supplier


class SupplierRepository:
    def get_for_business(self, db: Session, *, supplier_id: int, business_id: int) -> Supplier | None:
        return db.scalar(select(Supplier).where(Supplier.supplier_id == supplier_id, Supplier.business_id == business_id))

    def list_for_business(self, db: Session, *, business_id: int, skip: int, limit: int, search: str | None, category: str | None, status: str | None) -> list[Supplier]:
        stmt = select(Supplier).where(Supplier.business_id == business_id)
        if search:
            value = f"%{search.strip()}%"
            stmt = stmt.where(or_(Supplier.supplier_name.ilike(value), Supplier.contact_person.ilike(value), Supplier.email.ilike(value)))
        if category: stmt = stmt.where(Supplier.category == category)
        if status: stmt = stmt.where(Supplier.status == status.upper())
        return list(db.scalars(stmt.order_by(Supplier.supplier_id.desc()).offset(skip).limit(limit)).all())

    def count_for_business(self, db: Session, *, business_id: int, search: str | None, category: str | None, status: str | None) -> int:
        stmt = select(func.count()).select_from(Supplier).where(Supplier.business_id == business_id)
        if search:
            value = f"%{search.strip()}%"
            stmt = stmt.where(or_(Supplier.supplier_name.ilike(value), Supplier.contact_person.ilike(value), Supplier.email.ilike(value)))
        if category: stmt = stmt.where(Supplier.category == category)
        if status: stmt = stmt.where(Supplier.status == status.upper())
        return int(db.scalar(stmt) or 0)

repository = SupplierRepository()
