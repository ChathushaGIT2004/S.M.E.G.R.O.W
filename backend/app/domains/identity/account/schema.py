from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field, field_validator


class MyProfileUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    phone: str | None = Field(default=None, max_length=60)
    address: str | None = Field(default=None, max_length=500)
    nic: str | None = Field(default=None, max_length=100)
    dob: date | None = None
    bank_acc_no: str | None = Field(default=None, max_length=100)

    @field_validator("name", "phone", "address", "nic", "bank_acc_no", mode="before")
    @classmethod
    def clean_text(cls, value):
        if value is None:
            return None
        value = str(value).strip()
        return value or None


class MyProfileRead(BaseModel):
    user_id: int
    name: str
    email: str
    phone: str | None = None
    address: str | None = None
    nic: str | None = None
    dob: date | None = None
    bank_acc_no: str | None = None
    profile_image_url: str | None = None


class MyAccessRead(BaseModel):
    business_id: int
    business_name: str
    business_logo_url: str | None = None
    business_user_id: int
    role: str
    is_primary_owner: bool = False
    status: str
    permission_profile: str | None = None
    effective_permissions: list[str] = Field(default_factory=list)
    employment: dict[str, Any] = Field(default_factory=dict)


class MyPayrollRead(BaseModel):
    payroll_id: int
    payperiod_start_date: date
    payperiod_end_date: date
    basic_pay: Decimal
    overtime_pay: Decimal
    attendance_pay: Decimal
    bonus_pay: Decimal
    commission_pay: Decimal
    deduction_pay: Decimal
    total_pay: Decimal
    status: str
    generated_date: date
    payment_date: date | None = None


class MyPaymentsRead(BaseModel):
    this_month_total: Decimal = Decimal("0")
    paid_total: Decimal = Decimal("0")
    upcoming_total: Decimal = Decimal("0")
    pending_total: Decimal = Decimal("0")
    next_payment_date: date | None = None
    items: list[MyPayrollRead] = Field(default_factory=list)


class MyRequestRead(BaseModel):
    request_id: int
    requested_date: date
    request_type: str
    title: str
    description: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    requested_amount: Decimal | None = None
    request_data: dict[str, Any] = Field(default_factory=dict)
    status: str
    reviewed_date: date | None = None
    review_notes: str | None = None
    created_at: datetime


class MyMessageRead(BaseModel):
    notification_id: int
    notification_type: str
    title: str
    message: str
    severity: str
    entity_type: str | None = None
    entity_id: int | None = None
    is_read: bool
    created_at: datetime
    read_at: datetime | None = None




class MyOnboardingRead(BaseModel):
    business_id: int
    business_user_id: int
    role: str
    is_primary_owner: bool = False
    completed: bool = False
    completed_at: datetime | None = None
    version: str = "1"
    recommended_steps: list[str] = Field(default_factory=list)


class MyAccountSummaryRead(BaseModel):
    profile: MyProfileRead
    access: MyAccessRead
    payments: MyPaymentsRead
    pending_requests: int = 0
    unread_messages: int = 0
