from sqlalchemy import (
    Column,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB

from app.core.base import Base


class SalesDocumentLine(Base):
    __tablename__ = "sales_document_lines"

    line_id = Column(
        Integer,
        primary_key=True,
        index=True,
    )

    document_id = Column(
        Integer,
        ForeignKey(
            "sales_documents.document_id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    # NULL for manual products/services.
    inventory_id = Column(
        Integer,
        ForeignKey(
            "inventories.inventory_id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )

    # INVENTORY / MANUAL
    line_type = Column(
        String(30),
        nullable=False,
        index=True,
    )

    # Snapshot fields.
    item_name = Column(
        String(255),
        nullable=False,
    )

    item_code = Column(
        String(100),
        nullable=True,
    )

    description = Column(
        Text,
        nullable=True,
    )

    quantity = Column(
        Numeric(12, 3),
        nullable=False,
    )

    # Final quoted/invoiced price.
    unit_price = Column(
        Numeric(14, 2),
        nullable=False,
    )

    # Inventory standard price at the moment the line was created.
    # NULL for manual items or inventory items without a standard price.
    standard_unit_price = Column(
        Numeric(14, 2),
        nullable=True,
    )

    # INVENTORY_CURRENT / CUSTOM_OVERRIDE / MANUAL
    price_source = Column(
        String(30),
        nullable=False,
    )

    # Snapshot of inventory.price.current at document time.
    price_snapshot = Column(
        JSONB,
        nullable=True,
    )

    # Frozen primary product image at document-line creation time.
    image_snapshot = Column(JSONB, nullable=True)

    # Frozen cost at sale-document time. Used for historical profit analytics.
    unit_cost_snapshot = Column(
        Numeric(14, 2),
        nullable=True,
    )

    # quantity * unit_cost_snapshot
    cost_amount = Column(
        Numeric(14, 2),
        default=0,
        nullable=False,
    )

    # subtotal_amount - cost_amount (tax excluded)
    gross_profit = Column(
        Numeric(14, 2),
        default=0,
        nullable=False,
    )

    # quantity * unit_price
    base_amount = Column(
        Numeric(14, 2),
        nullable=False,
    )

    discount_amount = Column(
        Numeric(14, 2),
        default=0,
        nullable=False,
    )

    # base - discount
    subtotal_amount = Column(
        Numeric(14, 2),
        nullable=False,
    )

    tax_amount = Column(
        Numeric(14, 2),
        default=0,
        nullable=False,
    )

    # subtotal + tax
    total_amount = Column(
        Numeric(14, 2),
        nullable=False,
    )
