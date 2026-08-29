from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class InventoryImage(BaseModel):
    image_id: str | None = Field(default=None, max_length=64)
    url: str = Field(min_length=1, max_length=1000)
    alt: str | None = Field(default=None, max_length=255)
    is_primary: bool = False


class InventoryPriceInput(BaseModel):
    selling_price: Decimal | None = Field(default=None, ge=0)
    cost_price: Decimal | None = Field(default=None, ge=0)
    wholesale_price: Decimal | None = Field(default=None, ge=0)
    currency: str = Field(default="LKR", min_length=1, max_length=10)


class CurrentPriceRead(BaseModel):
    selling_price: Decimal | None = None
    cost_price: Decimal | None = None
    wholesale_price: Decimal | None = None
    currency: str

    from_: datetime = Field(alias="from")

    model_config = ConfigDict(populate_by_name=True)


class PriceHistoryRecord(BaseModel):
    selling_price: Decimal | None = None
    cost_price: Decimal | None = None
    wholesale_price: Decimal | None = None
    currency: str

    from_: datetime = Field(alias="from")
    to: datetime

    model_config = ConfigDict(populate_by_name=True)


class InventoryPriceRead(BaseModel):
    current: CurrentPriceRead | None = None
    history: list[PriceHistoryRecord] = Field(default_factory=list)


class InventoryCurrentPriceRead(BaseModel):
    inventory_id: int
    name: str
    current_price: CurrentPriceRead | None = None


class InventoryPriceHistoryRead(BaseModel):
    inventory_id: int
    name: str
    current_price: CurrentPriceRead | None = None
    history: list[PriceHistoryRecord] = Field(default_factory=list)


class InventoryCreate(BaseModel):
    inventory_type: str = Field(min_length=1, max_length=30)
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    serial_number: str | None = Field(default=None, max_length=100)

    current_stock: int = Field(default=0, ge=0)
    reorder_level: int = Field(default=0, ge=0)

    price: InventoryPriceInput | None = None
    images: list[InventoryImage] = Field(default_factory=list)

    production_recipe: dict[str, Any] | None = None
    status: str = "ACTIVE"


class InventoryUpdate(BaseModel):
    inventory_type: str | None = Field(default=None, max_length=30)
    name: str | None = Field(default=None, max_length=255)
    description: str | None = None
    serial_number: str | None = Field(default=None, max_length=100)

    reorder_level: int | None = Field(default=None, ge=0)

    # current_stock is intentionally excluded.
    # price is intentionally excluded.
    images: list[InventoryImage] | None = None
    production_recipe: dict[str, Any] | None = None

    status: str | None = None


class InventoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    inventory_id: int
    business_id: int

    inventory_type: str
    name: str
    description: str | None = None
    serial_number: str | None = None

    current_stock: int
    reorder_level: int

    # Latest AI planning snapshot (read-only from normal inventory CRUD).
    average_daily_demand: Decimal | None = None
    predicted_daily_demand: Decimal | None = None
    event_adjusted_daily_demand: Decimal | None = None
    demand_variability: Decimal | None = None
    dynamic_reorder_level: int | None = None
    safety_stock: int | None = None
    target_stock: int | None = None
    event_target_stock: int | None = None
    recommended_order_quantity: int | None = None
    event_stock_adjustment: int | None = None
    predicted_lead_time_days: Decimal | None = None
    stock_cover_days: Decimal | None = None
    movement_class: str | None = None
    inventory_ai_status: str | None = None
    ai_confidence: Decimal | None = None
    next_event_name: str | None = None
    next_event_date: date | None = None
    suggested_order_date: date | None = None
    ai_metrics_updated_at: datetime | None = None

    price: InventoryPriceRead | None = None
    images: list[InventoryImage] = Field(default_factory=list)
    production_recipe: dict[str, Any] | None = None

    created_at: datetime
    created_by: int | None = None

    updated_at: datetime
    updated_by: int | None = None

    status: str


class InventoryListItemRead(BaseModel):
    inventory_id: int
    inventory_type: str
    name: str
    description: str | None = None
    serial_number: str | None = None

    current_stock: int
    reorder_level: int

    average_daily_demand: Decimal | None = None
    predicted_daily_demand: Decimal | None = None
    event_adjusted_daily_demand: Decimal | None = None
    dynamic_reorder_level: int | None = None
    safety_stock: int | None = None
    target_stock: int | None = None
    event_target_stock: int | None = None
    recommended_order_quantity: int | None = None
    event_stock_adjustment: int | None = None
    predicted_lead_time_days: Decimal | None = None
    stock_cover_days: Decimal | None = None
    movement_class: str | None = None
    inventory_ai_status: str | None = None
    next_event_name: str | None = None
    next_event_date: date | None = None
    suggested_order_date: date | None = None
    ai_metrics_updated_at: datetime | None = None

    current_price: CurrentPriceRead | None = None
    images: list[InventoryImage] = Field(default_factory=list)

    status: str


class InventoryListRead(BaseModel):
    items: list[InventoryListItemRead]
    total: int
    skip: int
    limit: int


class InventoryPriceUpdate(BaseModel):
    price: InventoryPriceInput


class InventoryImagesUpdate(BaseModel):
    images: list[InventoryImage] = Field(default_factory=list)
