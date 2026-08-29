from __future__ import annotations

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, Field, model_validator


class HRPayrollGenerateRequest(BaseModel):
    business_user_id: int
    payperiod_start_date: date
    payperiod_end_date: date
    units_worked: Decimal | None = Field(
        default=None,
        ge=0,
        description="Days for DAILY pay or hours for HOURLY pay. Ignored for MONTHLY pay.",
    )
    overtime_hours: Decimal | None = Field(default=None, ge=0)
    use_approved_overtime_requests: bool = True
    bonus_pay: Decimal = Field(default=Decimal("0"), ge=0)
    commission_pay: Decimal = Field(default=Decimal("0"), ge=0)
    deduction_pay: Decimal = Field(default=Decimal("0"), ge=0)
    generated_date: date = Field(default_factory=date.today)

    @model_validator(mode="after")
    def validate_period(self):
        if self.payperiod_end_date < self.payperiod_start_date:
            raise ValueError("payperiod_end_date cannot be before payperiod_start_date.")
        return self


class PayrollCalculationRead(BaseModel):
    pay_type: str
    units_worked: Decimal | None = None
    overtime_hours: Decimal
    basic_pay: Decimal
    overtime_pay: Decimal
    attendance_pay: Decimal
    allowance_pay: Decimal
    manual_bonus_pay: Decimal
    commission_pay: Decimal
    deduction_pay: Decimal
    gross_pay: Decimal
    total_pay: Decimal
    source: dict
