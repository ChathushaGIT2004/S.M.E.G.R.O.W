from datetime import date, datetime
from decimal import Decimal
from typing import Any
from pydantic import BaseModel, ConfigDict, Field, model_validator


class PayrollCreate(BaseModel):
    business_user_id: int
    payperiod_start_date: date
    payperiod_end_date: date
    basic_pay: Decimal = Field(default=Decimal("0"), ge=0)
    overtime_pay: Decimal = Field(default=Decimal("0"), ge=0)
    attendance_pay: Decimal = Field(default=Decimal("0"), ge=0)
    bonus_pay: Decimal = Field(default=Decimal("0"), ge=0)
    commission_pay: Decimal = Field(default=Decimal("0"), ge=0)
    deduction_pay: Decimal = Field(default=Decimal("0"), ge=0)
    generated_date: date = Field(default_factory=date.today)

    @model_validator(mode="after")
    def validate_period(self):
        if self.payperiod_end_date < self.payperiod_start_date:
            raise ValueError("payperiod_end_date cannot be before payperiod_start_date.")
        return self


class PayrollUpdate(BaseModel):
    payperiod_start_date: date | None = None
    payperiod_end_date: date | None = None
    basic_pay: Decimal | None = Field(default=None, ge=0)
    overtime_pay: Decimal | None = Field(default=None, ge=0)
    attendance_pay: Decimal | None = Field(default=None, ge=0)
    bonus_pay: Decimal | None = Field(default=None, ge=0)
    commission_pay: Decimal | None = Field(default=None, ge=0)
    deduction_pay: Decimal | None = Field(default=None, ge=0)


class PayrollPayRequest(BaseModel):
    payment_date: date = Field(default_factory=date.today)
    transaction_method: str = Field(default="BANK", min_length=1, max_length=50)
    notes: str | None = Field(default=None, max_length=500)


class PayrollRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    payroll_id: int
    business_id: int
    business_user_id: int
    payperiod_start_date: date
    payperiod_end_date: date
    basic_pay: Decimal
    overtime_pay: Decimal
    attendance_pay: Decimal
    bonus_pay: Decimal
    commission_pay: Decimal
    deduction_pay: Decimal
    total_pay: Decimal
    payroll_data: dict[str, Any] = Field(default_factory=dict)
    generated_by: int | None = None
    approved_by: int | None = None
    generated_date: date
    payment_date: date | None = None
    paid_transaction_id: int | None = None
    status: str
    created_at: datetime
    updated_at: datetime


class PayrollListRead(BaseModel):
    items: list[PayrollRead]
    total: int
    skip: int
    limit: int
