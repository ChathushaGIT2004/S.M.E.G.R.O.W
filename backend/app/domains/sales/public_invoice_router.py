from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.session import get_db
from app.models.customer import CustomerInteraction
from app.domains.sales.documents.public_link import public_document_link_service
from app.domains.sales.documents.repository import repository

router = APIRouter(prefix="/public/invoices", tags=["Public Digital Invoice"])


class PublicInvoiceReviewCreate(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: str | None = Field(default=None, max_length=2000)


def _money(value: Any) -> float:
    try:
        return float(Decimal(value or 0))
    except Exception:
        return 0.0


def _feedback_for_document(db: Session, document_id: int) -> CustomerInteraction | None:
    return db.scalar(
        select(CustomerInteraction)
        .where(
            CustomerInteraction.sales_document_id == document_id,
            CustomerInteraction.interaction_type == "FEEDBACK",
        )
        .order_by(CustomerInteraction.interaction_id.desc())
    )


def _public_payment_payload(payment) -> dict[str, Any]:
    """Serialize the real FinancialTransaction payment shape for public invoices.

    Sales payments store the amount in ``transaction_amount``. An optional
    payment reference is encoded at the start of ``description`` as
    ``REF:<value>\n`` by SalesDocumentService. Keeping the same decode logic
    here prevents the public digital-invoice endpoint from trying to access
    non-existent ``amount`` / ``reference_number`` model attributes.
    """
    reference_number = None
    notes = payment.description
    if notes and notes.startswith("REF:"):
        first, _, rest = notes.partition("\n")
        reference_number = first[4:] or None
        notes = rest or None

    return {
        "transaction_id": payment.transaction_id,
        "payment_date": payment.transaction_date,
        "transaction_method": payment.transaction_method,
        "amount": _money(payment.transaction_amount),
        "reference_number": reference_number,
        "notes": notes,
        "status": payment.status,
    }


def _get_public_document(db: Session, token: str):
    resolved = public_document_link_service.decode_token(token)
    document = repository.get_document_for_business(
        db,
        document_id=resolved.document_id,
        business_id=resolved.business_id,
    )
    if document is None:
        raise HTTPException(status_code=404, detail="Invoice not found.")
    if document.document_type != "INVOICE":
        raise HTTPException(status_code=404, detail="Invoice not found.")
    if document.document_status in {"DRAFT", "CANCELLED"}:
        raise HTTPException(status_code=404, detail="This invoice is not publicly available.")
    return document, repository.list_lines(db, document_id=document.document_id)


def _payload(db: Session, document, lines) -> dict[str, Any]:
    business = dict(document.business_snapshot or {})
    settings = dict(document.invoice_settings_snapshot or {})
    customer = dict(document.customer_snapshot or {})
    payments = repository.list_payments(
        db,
        business_id=document.business_id,
        document_id=document.document_id,
    )
    feedback = _feedback_for_document(db, document.document_id)
    today = date.today()
    display_status = document.document_status
    if (
        document.document_status in {"ISSUED", "PARTIALLY_PAID"}
        and document.due_date
        and document.due_date < today
        and _money(document.remaining_amount) > 0
    ):
        display_status = "OVERDUE"

    return {
        "document": {
            "document_id": document.document_id,
            "document_number": document.document_number,
            "document_type": document.document_type,
            "document_status": document.document_status,
            "display_status": display_status,
            "document_date": document.document_date,
            "issued_date": document.issued_date,
            "due_date": document.due_date,
            "sale_channel": document.sale_channel,
            "currency": document.currency,
            "payment_terms": document.payment_terms,
            "notes": document.notes,
            "net_amount": _money(document.net_amount),
            "discount_amount": _money(document.discount_amount),
            "tax_amount": _money(document.tax_amount),
            "gross_amount": _money(document.gross_amount),
            "paid_amount": _money(document.paid_amount),
            "remaining_amount": _money(document.remaining_amount),
        },
        "business": business,
        "invoice_settings": settings,
        "customer": {
            "name": customer.get("name"),
            "contact_number": customer.get("contact_number"),
            "email": customer.get("email"),
            "address": customer.get("address"),
        },
        "lines": [
            {
                "line_id": line.line_id,
                "inventory_id": line.inventory_id,
                "item_name": line.item_name,
                "item_code": line.item_code,
                "description": line.description,
                "quantity": _money(line.quantity),
                "unit_price": _money(line.unit_price),
                "discount_amount": _money(line.discount_amount),
                "tax_amount": _money(line.tax_amount),
                "total_amount": _money(line.total_amount),
                "image_snapshot": line.image_snapshot,
            }
            for line in lines
        ],
        "payments": [
            _public_payment_payload(p)
            for p in payments
        ],
        "review": (
            {
                "submitted": True,
                "rating": int((feedback.interaction_data or {}).get("rating") or 0),
                "comment": (feedback.interaction_data or {}).get("comment") or feedback.notes,
                "submitted_date": feedback.interaction_at.date(),
            }
            if feedback
            else {"submitted": False}
        ),
        "review_allowed": feedback is None,
    }


@router.get("/{token}")
def get_digital_invoice(token: str, db: Session = Depends(get_db)):
    document, lines = _get_public_document(db, token)
    return {"success": True, "message": "Digital invoice retrieved.", "data": _payload(db, document, lines), "error": None}


@router.post("/{token}/review")
def submit_invoice_review(payload: PublicInvoiceReviewCreate, token: str, db: Session = Depends(get_db)):
    document, lines = _get_public_document(db, token)
    if _feedback_for_document(db, document.document_id) is not None:
        raise HTTPException(status_code=409, detail="A review has already been submitted for this invoice.")

    comment = payload.comment.strip() if payload.comment else None
    feedback = CustomerInteraction(
        business_id=document.business_id,
        customer_id=document.customer_id,
        interaction_type="FEEDBACK",
        subject="Digital invoice review",
        notes=comment or None,
        sales_document_id=document.document_id,
        interaction_data={"rating": payload.rating, "comment": comment or None, "submitted_date": date.today().isoformat()},
    )
    db.add(feedback)
    db.commit()
    db.refresh(feedback)
    return {
        "success": True,
        "message": "Thank you. Your review has been submitted.",
        "data": {"feedback_id": feedback.interaction_id, "rating": payload.rating, "submitted_date": feedback.interaction_at.date()},
        "error": None,
    }
