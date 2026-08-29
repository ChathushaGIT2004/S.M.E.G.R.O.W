from decimal import Decimal
from pydantic import BaseModel, Field

class ProductPerformanceItem(BaseModel):
    inventory_id:int|None=None
    product_name:str
    quantity_sold:Decimal
    order_count:int
    revenue:Decimal
    cost:Decimal
    gross_profit:Decimal
    margin_percent:Decimal
    performance_score:Decimal = Decimal("0")

class ProductPerformanceRead(BaseModel):
    items:list[ProductPerformanceItem]
    total:int

class ProductCombinationItem(BaseModel):
    product_a:str
    product_b:str
    orders_together:int
    support_percent:Decimal
    confidence_a_to_b_percent:Decimal
    confidence_b_to_a_percent:Decimal
    lift:Decimal
    combined_revenue:Decimal
    combined_profit:Decimal

class ProductCombinationRead(BaseModel):
    items:list[ProductCombinationItem]
    total_orders:int

class TrendPoint(BaseModel):
    period:str
    revenue:Decimal
    gross_profit:Decimal
    invoice_count:int

class TrendRead(BaseModel):
    items:list[TrendPoint]

class CustomerPerformanceItem(BaseModel):
    customer_id:int|None=None
    customer_name:str
    order_count:int
    revenue:Decimal
    gross_profit:Decimal
    outstanding:Decimal

class CustomerPerformanceRead(BaseModel):
    items:list[CustomerPerformanceItem]

class InventoryPerformanceItem(BaseModel):
    inventory_id:int
    product_name:str
    current_stock:int
    reorder_level:int
    quantity_sold:Decimal
    revenue:Decimal
    gross_profit:Decimal
    movement_class:str

class InventoryPerformanceRead(BaseModel):
    items:list[InventoryPerformanceItem]

class AnalyticsDashboardRead(BaseModel):
    revenue:Decimal
    gross_profit:Decimal
    profit_margin_percent:Decimal
    invoice_count:int
    average_order_value:Decimal
    top_selling_product:ProductPerformanceItem|None=None
    most_profitable_product:ProductPerformanceItem|None=None
    top_customer:CustomerPerformanceItem|None=None
    low_stock_count:int
    receivables:Decimal
    expenses:Decimal
    current_asset_value:Decimal
    outstanding_loan_balance:Decimal
    pending_accounting_count:int


class ModuleMetricItem(BaseModel):
    key: str
    label: str
    value: Decimal | int | str
    format: str = "number"
    note: str | None = None
    tone: str | None = None
    tag: str | None = None
    section: str | None = None


class ModuleMetricsRead(BaseModel):
    domain: str
    period_start: str
    period_end: str
    comparison_start: str
    comparison_end: str
    metrics: list[ModuleMetricItem]
