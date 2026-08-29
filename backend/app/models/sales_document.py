from sqlalchemy import (
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func

from app.core.base import Base


class SalesDocument(Base):
    __tablename__ = "sales_documents"

    document_id = Column(
        Integer,
        primary_key=True,
        index=True,
    )

    business_id = Column(
        Integer,
        ForeignKey(
            "businesses.business_id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    document_number = Column(
        String(80),
        unique=True,
        nullable=True,
        index=True,
    )

    # QUOTATION / INVOICE
    document_type = Column(
        String(30),
        nullable=False,
        index=True,
    )

    # DRAFT / ISSUED / ACCEPTED / REJECTED /
    # EXPIRED / PARTIALLY_PAID / PAID / CANCELLED
    document_status = Column(
        String(30),
        default="DRAFT",
        nullable=False,
        index=True,
    )

    document_date = Column(
        Date,
        nullable=False,
        index=True,
    )

    customer_id = Column(
        Integer,
        ForeignKey(
            "customers.customer_id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )

    # Snapshot protects old documents if customer details change.
    customer_snapshot = Column(
        JSONB,
        nullable=True,
    )

    issued_date = Column(
        Date,
        nullable=True,
    )

    expiry_date = Column(
        Date,
        nullable=True,
    )

    # Invoice due date is separate from quotation expiry.
    due_date = Column(Date, nullable=True, index=True)
    payment_terms = Column(Text, nullable=True)

    # Frozen business/branding state protects historical documents.
    business_snapshot = Column(JSONB, nullable=True)
    invoice_settings_snapshot = Column(JSONB, nullable=True)
    email_history = Column(JSONB, nullable=True)

    sale_channel = Column(
        String(30),
        nullable=True,
    )

    currency = Column(
        String(10),
        default="LKR",
        nullable=False,
    )

    notes = Column(
        Text,
        nullable=True,
    )

    # sum(quantity * unit_price)
    net_amount = Column(
        Numeric(14, 2),
        default=0,
        nullable=False,
    )

    discount_amount = Column(
        Numeric(14, 2),
        default=0,
        nullable=False,
    )

    tax_amount = Column(
        Numeric(14, 2),
        default=0,
        nullable=False,
    )

    # net - discount + tax
    gross_amount = Column(
        Numeric(14, 2),
        default=0,
        nullable=False,
    )

    paid_amount = Column(
        Numeric(14, 2),
        default=0,
        nullable=False,
    )

    remaining_amount = Column(
        Numeric(14, 2),
        default=0,
        nullable=False,
    )

    # Used when an INVOICE is created from a QUOTATION.
    source_document_id = Column(
        Integer,
        ForeignKey(
            "sales_documents.document_id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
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

    updated_by = Column(
        Integer,
        ForeignKey(
            "business_users.business_user_id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )
