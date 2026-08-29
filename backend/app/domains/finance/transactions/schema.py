from datetime import date, datetime
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field


class FinancialTransactionCreate(BaseModel):
    transaction_type: str = Field(min_length=1, max_length=50)
    transaction_date: date = Field(default_factory=date.today)
    transaction_method: str = Field(min_length=1, max_length=50)
    transaction_amount: Decimal = Field(gt=0)
    transaction_purpose: str | None = Field(default=None, max_length=255)
    reference_type: str | None = Field(default=None, max_length=50)
    reference_id: int | None = None
    description: str | None = None


class ReversalRequest(BaseModel):
    transaction_date: date = Field(default_factory=date.today)
    transaction_method: str = Field(default="REVERSAL", min_length=1, max_length=50)
    reason: str = Field(min_length=1, max_length=500)


class FinancialTransactionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    transaction_id: int
    business_id: int
    transaction_type: str
    transaction_date: date
    transaction_method: str
    transaction_amount: Decimal
    transaction_purpose: str | None = None
    reference_type: str | None = None
    reference_id: int | None = None
    description: str | None = None
    transaction_data: dict = Field(default_factory=dict)
    status: str
    reversal_of_transaction_id: int | None = None
    created_at: datetime
    updated_at: datetime
    created_by: int | None = None
    updated_by: int | None = None


class FinancialTransactionListRead(BaseModel):
    items: list[FinancialTransactionRead]
    total: int
    skip: int
    limit: int
