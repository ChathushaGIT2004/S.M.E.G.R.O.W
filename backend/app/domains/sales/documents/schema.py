from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


DocumentType = Literal["QUOTATION", "INVOICE"]
PriceType = Literal["selling_price", "wholesale_price"]


class CustomerSnapshotInput(BaseModel):
    name: str | None = Field(default=None, max_length=255)
    contact_number: str | None = Field(default=None, max_length=30)
    email: str | None = Field(default=None, max_length=255)
    address: str | None = None


class SalesLineCreate(BaseModel):
    inventory_id: int | None = None
    item_name: str | None = Field(default=None, max_length=255)
    item_code: str | None = Field(default=None, max_length=100)
    description: str | None = None
    quantity: Decimal = Field(gt=0)
    unit_price: Decimal | None = Field(default=None, ge=0)
    price_type: PriceType = "selling_price"
    unit_cost: Decimal | None = Field(default=None, ge=0)
    discount_amount: Decimal = Field(default=Decimal("0"), ge=0)
    tax_amount: Decimal = Field(default=Decimal("0"), ge=0)

    @model_validator(mode="after")
    def validate_manual_line(self):
        if self.inventory_id is None:
            if not self.item_name:
                raise ValueError("item_name is required for a manual line.")
            if self.unit_price is None:
                raise ValueError("unit_price is required for a manual line.")
        return self


class SalesLineUpdate(BaseModel):
    item_name: str | None = Field(default=None, max_length=255)
    item_code: str | None = Field(default=None, max_length=100)
    description: str | None = None
    quantity: Decimal | None = Field(default=None, gt=0)
    unit_price: Decimal | None = Field(default=None, ge=0)
    unit_cost: Decimal | None = Field(default=None, ge=0)
    discount_amount: Decimal | None = Field(default=None, ge=0)
    tax_amount: Decimal | None = Field(default=None, ge=0)


class SalesLineRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    line_id: int
    document_id: int
    inventory_id: int | None = None
    line_type: str
    item_name: str
    item_code: str | None = None
    description: str | None = None
    quantity: Decimal
    unit_price: Decimal
    standard_unit_price: Decimal | None = None
    unit_cost_snapshot: Decimal | None = None
    cost_amount: Decimal
    gross_profit: Decimal
    price_source: str
    price_snapshot: dict[str, Any] | None = None
    image_snapshot: dict[str, Any] | None = None
    base_amount: Decimal
    discount_amount: Decimal
    subtotal_amount: Decimal
    tax_amount: Decimal
    total_amount: Decimal


class SalesPaymentRead(BaseModel):
    transaction_id: int
    payment_date: date
    transaction_method: str
    amount: Decimal
    reference_number: str | None = None
    notes: str | None = None
    status: str


class SalesDocumentCreate(BaseModel):
    document_type: DocumentType
    document_date: date = Field(default_factory=date.today)
    customer_id: int | None = None
    customer: CustomerSnapshotInput | None = None
    issued_date: date | None = None
    expiry_date: date | None = None
    due_date: date | None = None
    payment_terms: str | None = Field(default=None, max_length=1000)
    sale_channel: str | None = Field(default=None, max_length=30)
    currency: str = Field(default="LKR", max_length=10)
    notes: str | None = None
    lines: list[SalesLineCreate] = Field(min_length=1)


class SalesDocumentUpdate(BaseModel):
    customer_id: int | None = None
    customer: CustomerSnapshotInput | None = None
    document_date: date | None = None
    issued_date: date | None = None
    expiry_date: date | None = None
    due_date: date | None = None
    payment_terms: str | None = Field(default=None, max_length=1000)
    sale_channel: str | None = Field(default=None, max_length=30)
    currency: str | None = Field(default=None, max_length=10)
    notes: str | None = None


class SalesDocumentSummaryRead(BaseModel):
    document_id: int
    document_number: str | None
    document_type: str
    document_status: str
    display_status: str | None = None
    document_date: date
    due_date: date | None = None
    is_overdue: bool = False
    customer_id: int | None = None
    customer_snapshot: dict[str, Any] | None = None
    currency: str
    net_amount: Decimal
    discount_amount: Decimal
    tax_amount: Decimal
    gross_amount: Decimal
    paid_amount: Decimal
    remaining_amount: Decimal
    source_document_id: int | None = None
    created_at: datetime
    created_by: int | None = None


class SalesDocumentRead(BaseModel):
    document_id: int
    business_id: int
    document_number: str | None
    document_type: str
    document_status: str
    display_status: str | None = None
    document_date: date
    customer_id: int | None = None
    customer_snapshot: dict[str, Any] | None = None
    issued_date: date | None = None
    expiry_date: date | None = None
    due_date: date | None = None
    is_overdue: bool = False
    payment_terms: str | None = None
    sale_channel: str | None = None
    currency: str
    notes: str | None = None
    net_amount: Decimal
    discount_amount: Decimal
    tax_amount: Decimal
    gross_amount: Decimal
    paid_amount: Decimal
    remaining_amount: Decimal
    source_document_id: int | None = None
    business_snapshot: dict[str, Any] | None = None
    invoice_settings_snapshot: dict[str, Any] | None = None
    email_history: list[dict[str, Any]] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
    created_by: int | None = None
    updated_by: int | None = None
    lines: list[SalesLineRead]
    payment_history: list[SalesPaymentRead] = Field(default_factory=list)


class SalesDocumentListRead(BaseModel):
    items: list[SalesDocumentSummaryRead]
    total: int
    skip: int
    limit: int


class ConvertQuotationRequest(BaseModel):
    document_date: date = Field(default_factory=date.today)
    issued_date: date | None = None
    due_date: date | None = None
    payment_terms: str | None = Field(default=None, max_length=1000)
    sale_channel: str | None = Field(default=None, max_length=30)


class SalesPaymentRequest(BaseModel):
    amount: Decimal = Field(gt=0)
    payment_date: date = Field(default_factory=date.today)
    transaction_method: str = Field(default="CASH", min_length=1, max_length=50)
    reference_number: str | None = Field(default=None, max_length=100)
    notes: str | None = Field(default=None, max_length=500)


class SalesCancelRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=500)
