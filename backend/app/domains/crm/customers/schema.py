from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class CustomerCreate(BaseModel):
    customer_name: str = Field(min_length=1, max_length=255)
    contact_number: str | None = Field(default=None, max_length=30)
    address: str | None = None
    email: EmailStr | None = None


class CustomerUpdate(BaseModel):
    customer_name: str | None = Field(default=None, min_length=1, max_length=255)
    contact_number: str | None = Field(default=None, max_length=30)
    address: str | None = None
    email: EmailStr | None = None
    status: str | None = Field(default=None, max_length=30)


class CustomerRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    customer_id: int
    business_id: int
    customer_name: str
    contact_number: str | None = None
    address: str | None = None
    email: str | None = None
    status: str
    created_at: datetime
    updated_at: datetime
    created_by: int | None = None
    updated_by: int | None = None


class CustomerListRead(BaseModel):
    items: list[CustomerRead]
    total: int
    skip: int
    limit: int


# ============================================================
# CRM / CUSTOMER INTELLIGENCE
# Derived dynamically from existing customer, sales and feedback tables.
# No new database tables are required.
# ============================================================

CustomerSegment = Literal[
    "PROSPECT",
    "NEW",
    "ACTIVE",
    "LOYAL",
    "VIP",
    "AT_RISK",
    "INACTIVE",
    "CREDIT_RISK",
]


class CustomerRFM(BaseModel):
    recency_days: int | None = None
    recency_score: int = Field(ge=1, le=5)
    frequency: int = 0
    frequency_score: int = Field(ge=1, le=5)
    monetary: float = 0.0
    monetary_score: int = Field(ge=1, le=5)
    rfm_score: int = Field(ge=3, le=15)


class CustomerFeedbackSummary(BaseModel):
    feedback_count: int = 0
    average_rating: float | None = None
    positive_count: int = 0
    neutral_count: int = 0
    negative_count: int = 0
    negative_ratio: float = 0.0


class CustomerPaymentSummary(BaseModel):
    invoiced_amount: float = 0.0
    paid_amount: float = 0.0
    outstanding_amount: float = 0.0
    outstanding_invoice_count: int = 0
    oldest_outstanding_days: int | None = None
    outstanding_ratio: float = 0.0


class FavoriteItem(BaseModel):
    inventory_id: int | None = None
    item_name: str
    quantity: float = 0.0
    revenue: float = 0.0


class CustomerCRMProfile(BaseModel):
    customer_id: int
    customer_name: str
    email: str | None = None
    contact_number: str | None = None
    status: str

    first_purchase_date: date | None = None
    last_purchase_date: date | None = None
    active_months: float = 0.0
    total_orders: int = 0
    total_spent: float = 0.0
    average_order_value: float = 0.0
    estimated_annual_value: float = 0.0

    rfm: CustomerRFM
    payment: CustomerPaymentSummary
    feedback: CustomerFeedbackSummary
    favorite_item: FavoriteItem | None = None

    crm_score: float = Field(ge=0, le=100)
    segment: CustomerSegment
    risk_flags: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)


class CustomerCRMOverview(BaseModel):
    total_customers: int = 0
    customers_with_sales: int = 0
    total_customer_revenue: float = 0.0
    average_customer_value: float = 0.0
    total_outstanding: float = 0.0
    average_rating: float | None = None
    repeat_customer_rate: float = 0.0
    segments: dict[str, int] = Field(default_factory=dict)
    top_customer: CustomerCRMProfile | None = None
    highest_risk_customer: CustomerCRMProfile | None = None


class CustomerPurchaseHistoryItem(BaseModel):
    document_id: int
    document_number: str | None = None
    document_date: date
    document_status: str
    gross_amount: float
    paid_amount: float
    remaining_amount: float


class CustomerFeedbackItem(BaseModel):
    feedback_id: int
    sales_document_id: int
    rating: int
    comment: str | None = None
    submitted_date: date
    sentiment: Literal["POSITIVE", "NEUTRAL", "NEGATIVE"]


class CustomerCRMList(BaseModel):
    items: list[CustomerCRMProfile]
    total: int
    generated_at: datetime
