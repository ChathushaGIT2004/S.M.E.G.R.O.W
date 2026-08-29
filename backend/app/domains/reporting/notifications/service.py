from datetime import date, datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.models.inventory import Inventory
from app.models.notification import Notification
from app.models.sales_document import SalesDocument
from app.models.tax import TaxPaymentRecord
from .schema import NotificationRead


class NotificationService:
    def _upsert_open(self, db: Session, *, business_id: int, notification_type: str, title: str, message: str, severity: str, entity_type: str, entity_id: int):
        existing = db.scalar(select(Notification).where(
            Notification.business_id == business_id,
            Notification.notification_type == notification_type,
            Notification.entity_type == entity_type,
            Notification.entity_id == entity_id,
            Notification.status == "OPEN",
        ))
        if existing:
            existing.title = title; existing.message = message; existing.severity = severity
            return existing, False
        row = Notification(
            business_id=business_id, notification_type=notification_type, title=title,
            message=message, severity=severity, entity_type=entity_type,
            entity_id=entity_id, status="OPEN", is_read=False,
        )
        db.add(row); db.flush(); return row, True


    def send_to_member(
        self,
        db: Session,
        *,
        business_id: int,
        business_user_id: int,
        notification_type: str,
        title: str,
        message: str,
        entity_type: str | None = None,
        entity_id: int | None = None,
        severity: str = "INFO",
    ) -> Notification:
        """Create/update a personal inbox message without committing the caller's transaction."""
        existing = None
        if entity_type is not None and entity_id is not None:
            existing = db.scalar(select(Notification).where(
                Notification.business_id == business_id,
                Notification.business_user_id == business_user_id,
                Notification.notification_type == notification_type,
                Notification.entity_type == entity_type,
                Notification.entity_id == entity_id,
                Notification.status == "OPEN",
            ))
        if existing is not None:
            existing.title = title
            existing.message = message
            existing.severity = severity
            existing.is_read = False
            existing.read_at = None
            return existing
        row = Notification(
            business_id=business_id,
            business_user_id=business_user_id,
            notification_type=notification_type,
            title=title,
            message=message,
            severity=severity,
            entity_type=entity_type,
            entity_id=entity_id,
            status="OPEN",
            is_read=False,
        )
        db.add(row)
        db.flush()
        return row

    def generate(self, db: Session, *, business_id: int):
        created = 0
        low_stock = list(db.scalars(select(Inventory).where(
            Inventory.business_id == business_id,
            Inventory.status == "ACTIVE",
            Inventory.current_stock <= Inventory.reorder_level,
        )).all())
        for item in low_stock:
            _, is_new = self._upsert_open(
                db, business_id=business_id, notification_type="LOW_STOCK",
                title=f"Low stock: {item.name}",
                message=f"Current stock is {item.current_stock}; reorder level is {item.reorder_level}.",
                severity="HIGH" if item.current_stock <= 0 else "MEDIUM",
                entity_type="INVENTORY", entity_id=item.inventory_id,
            )
            created += int(is_new)

        overdue_before = date.today() - timedelta(days=30)
        invoices = list(db.scalars(select(SalesDocument).where(
            SalesDocument.business_id == business_id,
            SalesDocument.document_type == "INVOICE",
            SalesDocument.remaining_amount > 0,
            SalesDocument.document_date <= overdue_before,
            SalesDocument.document_status.in_(["ISSUED", "PARTIALLY_PAID"]),
        )).all())
        for invoice in invoices:
            _, is_new = self._upsert_open(
                db, business_id=business_id, notification_type="UNPAID_INVOICE",
                title=f"Invoice overdue: {invoice.document_number or invoice.document_id}",
                message=f"Rs. {invoice.remaining_amount} remains unpaid for more than 30 days.",
                severity="MEDIUM", entity_type="SALES_DOCUMENT", entity_id=invoice.document_id,
            )
            created += int(is_new)

        taxes = list(db.scalars(select(TaxPaymentRecord).where(
            TaxPaymentRecord.business_id == business_id,
            TaxPaymentRecord.due_date.is_not(None),
            TaxPaymentRecord.due_date < date.today(),
            TaxPaymentRecord.status.in_(["DUE", "PARTIALLY_PAID"]),
        )).all())
        for tax in taxes:
            _, is_new = self._upsert_open(
                db, business_id=business_id, notification_type="OVERDUE_TAX",
                title="Tax payment overdue",
                message=f"Tax record {tax.record_id} is overdue. Amount due: Rs. {tax.amount_due}.",
                severity="HIGH", entity_type="TAX_PAYMENT", entity_id=tax.record_id,
            )
            created += int(is_new)

        db.commit()
        return APIResponse(success=True, message="Business alerts refreshed.", data={"created": created}, error=None)

    def list(self, db: Session, *, business_id: int, unread_only: bool = False):
        # The business alerts screen only exposes business-wide notifications.
        # Personal payroll/request/access messages are read through My Account.
        stmt = select(Notification).where(
            Notification.business_id == business_id,
            Notification.business_user_id.is_(None),
            Notification.status == "OPEN",
        )
        if unread_only:
            stmt = stmt.where(Notification.is_read.is_(False))
        rows = list(db.scalars(stmt.order_by(Notification.created_at.desc())).all())
        return APIResponse(success=True, message="Notifications retrieved.", data=[NotificationRead.model_validate(x) for x in rows], error=None)

    def mark_read(self, db: Session, *, business_id: int, notification_id: int):
        row = db.scalar(select(Notification).where(
            Notification.business_id == business_id,
            Notification.business_user_id.is_(None),
            Notification.notification_id == notification_id,
        ))
        if not row:
            raise HTTPException(status_code=404, detail="Notification not found.")
        row.is_read = True; row.read_at = datetime.utcnow()
        db.commit(); db.refresh(row)
        return APIResponse(success=True, message="Notification marked as read.", data=NotificationRead.model_validate(row), error=None)

    def close(self, db: Session, *, business_id: int, notification_id: int):
        row = db.scalar(select(Notification).where(
            Notification.business_id == business_id,
            Notification.business_user_id.is_(None),
            Notification.notification_id == notification_id,
        ))
        if not row:
            raise HTTPException(status_code=404, detail="Notification not found.")
        row.status = "CLOSED"; row.is_read = True; row.read_at = row.read_at or datetime.utcnow()
        db.commit(); db.refresh(row)
        return APIResponse(success=True, message="Notification closed.", data=NotificationRead.model_validate(row), error=None)


service = NotificationService()
