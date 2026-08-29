from datetime import date, datetime
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field


class ExpenseCreate(BaseModel):
    expense_type: str = Field(min_length=1, max_length=50)
    expense_date: date = Field(default_factory=date.today)
    expense_amount: Decimal = Field(gt=0)
    expense_description: str | None = None


class ExpenseUpdate(BaseModel):
    expense_type: str | None = Field(default=None, min_length=1, max_length=50)
    expense_date: date | None = None
    expense_amount: Decimal | None = Field(default=None, gt=0)
    expense_description: str | None = None


class ExpenseReviewRequest(BaseModel):
    notes: str | None = Field(default=None, max_length=500)


class ExpensePayRequest(BaseModel):
    payment_date: date = Field(default_factory=date.today)
    transaction_method: str = Field(default="CASH", min_length=1, max_length=50)
    notes: str | None = Field(default=None, max_length=500)


class ExpenseRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    expense_id: int
    business_id: int
    expense_type: str
    expense_date: date
    expense_amount: Decimal
    expense_description: str | None = None
    status: str
    approved_by: int | None = None
    paid_transaction_id: int | None = None
    created_at: datetime
    created_by: int | None = None
    updated_at: datetime
    updated_by: int | None = None


class ExpenseListRead(BaseModel):
    items: list[ExpenseRead]
    total: int
    skip: int
    limit: int

class ExpenseClassificationRequest(BaseModel):
    description: str = Field(min_length=2, max_length=1000)
    amount: Decimal | None = Field(default=None, ge=0)
    business_category: str | None = None


class ExpenseClassificationRead(BaseModel):
    category: str
    confidence: float
    requires_confirmation: bool
    method: str
    model_name: str
    model_version: str
    probabilities: dict = Field(default_factory=dict)
    matched_keywords: list[str] = Field(default_factory=list)
