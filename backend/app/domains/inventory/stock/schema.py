from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator


class StockCostBreakdown(BaseModel):
    purchase_or_material_cost: Decimal = Field(default=Decimal("0"), ge=0)
    labour_cost: Decimal = Field(default=Decimal("0"), ge=0)
    utilities_cost: Decimal = Field(default=Decimal("0"), ge=0)
    transport_cost: Decimal = Field(default=Decimal("0"), ge=0)
    packaging_cost: Decimal = Field(default=Decimal("0"), ge=0)
    machine_or_production_cost: Decimal = Field(default=Decimal("0"), ge=0)
    storage_cost: Decimal = Field(default=Decimal("0"), ge=0)
    wastage_cost: Decimal = Field(default=Decimal("0"), ge=0)
    tax_or_duty_cost: Decimal = Field(default=Decimal("0"), ge=0)
    other_cost: Decimal = Field(default=Decimal("0"), ge=0)


class PriceCalculatorRequest(BaseModel):
    inventory_id: int
    quantity: int = Field(gt=0)
    costs: StockCostBreakdown
    desired_gross_margin_percent: Decimal = Field(default=25, ge=0, lt=95)
    desired_wholesale_gross_margin_percent: Decimal = Field(default=15, ge=0, lt=95)
    peer_window_days: int = Field(default=90, ge=30, le=365)
    include_peer_benchmark: bool = True


class PeerPriceBenchmarkRead(BaseModel):
    available: bool
    reason: str | None = None
    window_days: int
    similar_product_count: int = 0
    business_count: int = 0
    transaction_count: int = 0
    lower_typical_price: Decimal | None = None
    median_price: Decimal | None = None
    upper_typical_price: Decimal | None = None
    latest_sale_date: date | None = None


class PriceScenarioRead(BaseModel):
    price: Decimal
    profit_per_unit: Decimal
    gross_margin_percent: Decimal
    markup_percent: Decimal
    estimated_batch_revenue: Decimal
    estimated_batch_gross_profit: Decimal
    price_vs_current_percent: Decimal | None = None
    price_vs_peer_median_percent: Decimal | None = None


class PriceCalculatorRead(BaseModel):
    inventory_id: int
    product_name: str
    quantity: int
    currency: str = "LKR"
    cost_breakdown: dict[str, Decimal]
    total_batch_cost: Decimal
    batch_cost_per_unit: Decimal
    current_cost_per_unit: Decimal | None = None
    blended_cost_per_unit: Decimal
    pricing_cost_basis: Decimal
    desired_gross_margin_percent: Decimal
    minimum_safe_price: Decimal
    minimum_wholesale_safe_price: Decimal
    competitive_price: Decimal
    recommended_price: Decimal
    profit_focused_price: Decimal
    current_selling_price: Decimal | None = None
    current_wholesale_price: Decimal | None = None
    own_recent_median_price: Decimal | None = None
    peer_benchmark: PeerPriceBenchmarkRead
    minimum_scenario: PriceScenarioRead
    competitive_scenario: PriceScenarioRead
    recommended_scenario: PriceScenarioRead
    profit_focused_scenario: PriceScenarioRead
    explanation: list[str] = Field(default_factory=list)


class StockMovementCreate(BaseModel):
    inventory_id: int
    movement_type: Literal["IN", "OUT", "ADJUSTMENT"]
    stock_amount: int | None = Field(default=None, gt=0)
    adjusted_stock: int | None = Field(default=None, ge=0)
    source_type: str = Field(default="MANUAL", min_length=1, max_length=50)
    unit_cost: Decimal | None = Field(default=None, ge=0)
    # Selling price attached to this specific incoming stock batch.
    selling_price: Decimal | None = Field(default=None, gt=0)
    wholesale_price: Decimal | None = Field(default=None, gt=0)
    cost_breakdown: StockCostBreakdown | None = None
    desired_gross_margin_percent: Decimal | None = Field(default=None, ge=0, lt=95)
    desired_wholesale_gross_margin_percent: Decimal | None = Field(default=None, ge=0, lt=95)
    reference_type: str | None = Field(default=None, max_length=50)
    reference_id: int | None = None
    movement_date: date = Field(default_factory=date.today)
    supplier_id: int | None = None
    remarks: str | None = None

    @model_validator(mode="after")
    def validate_quantity(self):
        if self.movement_type in {"IN", "OUT"} and self.stock_amount is None:
            raise ValueError("stock_amount is required for IN and OUT movements.")
        if self.movement_type == "ADJUSTMENT" and self.adjusted_stock is None:
            raise ValueError("adjusted_stock is required for ADJUSTMENT movements.")
        if self.cost_breakdown is not None and self.movement_type != "IN":
            raise ValueError("Detailed stock costs can only be recorded for IN movements.")
        if self.selling_price is not None and self.movement_type != "IN":
            raise ValueError("A stock-batch retail selling price can only be recorded for IN movements.")
        if self.wholesale_price is not None and self.movement_type != "IN":
            raise ValueError("A stock-batch wholesale price can only be recorded for IN movements.")
        return self


class StockMovementRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    movement_id: int
    inventory_id: int
    movement_type: str
    source_type: str
    stock_amount: int
    available_stock: int
    unit_cost: Decimal | None = None
    selling_price: Decimal | None = None
    wholesale_price: Decimal | None = None
    cost_breakdown: dict | None = None
    total_batch_cost: Decimal | None = None
    pricing_snapshot: dict | None = None
    reference_type: str | None = None
    reference_id: int | None = None
    movement_date: date
    supplier_id: int | None = None
    remarks: str | None = None
    created_at: datetime
    created_by: int | None = None


class StockMovementListRead(BaseModel):
    items: list[StockMovementRead]
    total: int
    skip: int
    limit: int
