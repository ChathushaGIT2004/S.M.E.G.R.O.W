from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session
from app.models.customer import Customer, CustomerInteraction
from app.models.item import SalesDocumentLine
from app.models.sales_document import SalesDocument

VALID_INVOICE_STATUSES = {"ISSUED", "PARTIALLY_PAID", "PAID"}


class CustomerRepository:
    def get_for_business(self, db: Session, *, customer_id: int, business_id: int) -> Customer | None:
        return db.scalar(select(Customer).where(Customer.customer_id == customer_id, Customer.business_id == business_id))

    def list_for_business(self, db: Session, *, business_id: int, skip: int, limit: int, search: str | None, status: str | None) -> list[Customer]:
        stmt = select(Customer).where(Customer.business_id == business_id)
        if search:
            value = f"%{search.strip()}%"
            stmt = stmt.where(or_(Customer.customer_name.ilike(value), Customer.email.ilike(value), Customer.contact_number.ilike(value)))
        if status:
            stmt = stmt.where(Customer.status == status.upper())
        return list(db.scalars(stmt.order_by(Customer.customer_id.desc()).offset(skip).limit(limit)).all())

    def count_for_business(self, db: Session, *, business_id: int, search: str | None, status: str | None) -> int:
        stmt = select(func.count()).select_from(Customer).where(Customer.business_id == business_id)
        if search:
            value = f"%{search.strip()}%"
            stmt = stmt.where(or_(Customer.customer_name.ilike(value), Customer.email.ilike(value), Customer.contact_number.ilike(value)))
        if status:
            stmt = stmt.where(Customer.status == status.upper())
        return int(db.scalar(stmt) or 0)

    # ------------------------------------------------------------
    # CRM / customer intelligence queries
    # ------------------------------------------------------------

    def crm_list_customers(self, db: Session, *, business_id: int, status: str | None = "ACTIVE") -> list[Customer]:
        stmt = select(Customer).where(Customer.business_id == business_id)
        if status:
            stmt = stmt.where(Customer.status == status.upper())
        return list(db.scalars(stmt.order_by(Customer.customer_id)).all())

    def customer_invoices(self, db: Session, *, business_id: int, customer_id: int) -> list[SalesDocument]:
        stmt = (
            select(SalesDocument)
            .where(
                SalesDocument.business_id == business_id,
                SalesDocument.customer_id == customer_id,
                SalesDocument.document_type == "INVOICE",
                SalesDocument.document_status.in_(VALID_INVOICE_STATUSES),
            )
            .order_by(SalesDocument.document_date.desc(), SalesDocument.document_id.desc())
        )
        return list(db.scalars(stmt).all())

    def oldest_outstanding_date(self, db: Session, *, business_id: int, customer_id: int):
        return db.scalar(
            select(func.min(SalesDocument.document_date)).where(
                SalesDocument.business_id == business_id,
                SalesDocument.customer_id == customer_id,
                SalesDocument.document_type == "INVOICE",
                SalesDocument.document_status.in_(VALID_INVOICE_STATUSES),
                SalesDocument.remaining_amount > 0,
            )
        )

    def customer_feedback_rows(self, db: Session, *, business_id: int, customer_id: int) -> list[CustomerInteraction]:
        stmt = (
            select(CustomerInteraction)
            .where(
                CustomerInteraction.business_id == business_id,
                CustomerInteraction.customer_id == customer_id,
                CustomerInteraction.interaction_type == "FEEDBACK",
            )
            .order_by(CustomerInteraction.interaction_at.desc(), CustomerInteraction.interaction_id.desc())
        )
        return list(db.scalars(stmt).all())

    def favorite_item(self, db: Session, *, business_id: int, customer_id: int):
        return db.execute(
            select(
                SalesDocumentLine.inventory_id,
                SalesDocumentLine.item_name,
                func.coalesce(func.sum(SalesDocumentLine.quantity), 0).label("qty"),
                func.coalesce(func.sum(SalesDocumentLine.total_amount), 0).label("revenue"),
            )
            .join(SalesDocument, SalesDocumentLine.document_id == SalesDocument.document_id)
            .where(
                SalesDocument.business_id == business_id,
                SalesDocument.customer_id == customer_id,
                SalesDocument.document_type == "INVOICE",
                SalesDocument.document_status.in_(VALID_INVOICE_STATUSES),
            )
            .group_by(SalesDocumentLine.inventory_id, SalesDocumentLine.item_name)
            .order_by(
                func.sum(SalesDocumentLine.quantity).desc(),
                func.sum(SalesDocumentLine.total_amount).desc(),
            )
            .limit(1)
        ).first()


repository = CustomerRepository()
