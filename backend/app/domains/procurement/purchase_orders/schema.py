from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class PurchaseOrderLineCreate(BaseModel):
    inventory_id: int
    ordered_quantity: int = Field(gt=0)
    unit_cost: Decimal = Field(ge=0)


class PurchaseOrderCreate(BaseModel):
    supplier_id: int
    order_date: date = Field(default_factory=date.today)
    expected_delivery_date: date | None = None
    notes: str | None = None
    lines: list[PurchaseOrderLineCreate] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def validate_dates(self):
        if self.expected_delivery_date and self.expected_delivery_date < self.order_date:
            raise ValueError("expected_delivery_date cannot be before order_date.")
        return self


class PurchaseOrderUpdate(BaseModel):
    expected_delivery_date: date | None = None
    notes: str | None = None
    status: Literal["DRAFT", "ORDERED", "CANCELLED"] | None = None


class PurchaseOrderReceiveLine(BaseModel):
    line_id: int
    received_quantity: int = Field(ge=0)


class PurchaseOrderReceive(BaseModel):
    actual_delivery_date: date = Field(default_factory=date.today)
    lines: list[PurchaseOrderReceiveLine] | None = None
    mark_complete: bool = True


class PurchaseOrderLineRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    line_id: int
    purchase_order_id: int
    inventory_id: int
    ordered_quantity: int
    received_quantity: int
    unit_cost: Decimal


class PurchaseOrderRead(BaseModel):
    purchase_order_id: int
    business_id: int
    supplier_id: int
    order_date: date
    expected_delivery_date: date | None = None
    actual_delivery_date: date | None = None
    status: str
    total_amount: Decimal
    notes: str | None = None
    created_at: datetime
    updated_at: datetime
    created_by: int | None = None
    updated_by: int | None = None
    lines: list[PurchaseOrderLineRead] = Field(default_factory=list)


class PurchaseOrderListRead(BaseModel):
    items: list[PurchaseOrderRead]
    total: int
    skip: int
    limit: int
