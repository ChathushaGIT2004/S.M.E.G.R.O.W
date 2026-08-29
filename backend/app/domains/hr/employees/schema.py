from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

from app.domains.hr.constants import EMPLOYMENT_TYPES, PAY_TYPES, PERMISSION_PROFILES


class SalaryConfig(BaseModel):
    pay_type: str
    basic_salary: Decimal | None = Field(default=None, ge=0)
    daily_rate: Decimal | None = Field(default=None, ge=0)
    hourly_rate: Decimal | None = Field(default=None, ge=0)
    currency: str = Field(default="LKR", min_length=3, max_length=3)

    @model_validator(mode="after")
    def validate_salary(self):
        self.pay_type = self.pay_type.upper()
        if self.pay_type not in PAY_TYPES:
            raise ValueError(f"pay_type must be one of: {', '.join(PAY_TYPES)}")

        if self.pay_type == "MONTHLY" and self.basic_salary is None:
            raise ValueError("basic_salary is required for MONTHLY pay.")
        if self.pay_type == "DAILY" and self.daily_rate is None:
            raise ValueError("daily_rate is required for DAILY pay.")
        if self.pay_type == "HOURLY" and self.hourly_rate is None:
            raise ValueError("hourly_rate is required for HOURLY pay.")

        self.currency = self.currency.upper()
        return self


class OvertimeConfig(BaseModel):
    enabled: bool = False
    hourly_rate: Decimal | None = Field(default=None, ge=0)
    maximum_hours_per_month: Decimal | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def validate_overtime(self):
        if self.enabled and self.hourly_rate is None:
            raise ValueError("hourly_rate is required when overtime is enabled.")
        return self


class OtherAllowance(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    amount: Decimal = Field(ge=0)


class AllowanceConfig(BaseModel):
    transport: Decimal = Field(default=Decimal("0"), ge=0)
    meal: Decimal = Field(default=Decimal("0"), ge=0)
    attendance: Decimal = Field(default=Decimal("0"), ge=0)
    other: list[OtherAllowance] = Field(default_factory=list)


class WorkingConfig(BaseModel):
    hours_per_day: Decimal | None = Field(default=None, gt=0, le=24)
    days_per_week: Decimal | None = Field(default=None, gt=0, le=7)


class EmploymentData(BaseModel):
    employee_code: str | None = Field(default=None, max_length=60)
    designation: str | None = Field(default=None, max_length=120)
    department: str | None = Field(default=None, max_length=120)
    notes: str | None = Field(default=None, max_length=1000)


class EmployeeRoleData(BaseModel):
    employment: EmploymentData = Field(default_factory=EmploymentData)
    salary: SalaryConfig
    overtime: OvertimeConfig = Field(default_factory=OvertimeConfig)
    allowances: AllowanceConfig = Field(default_factory=AllowanceConfig)
    working: WorkingConfig = Field(default_factory=WorkingConfig)


class EmployeeCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=60)
    nic: str | None = Field(default=None, max_length=100)
    dob: date | None = None
    bank_acc_no: str | None = Field(default=None, max_length=100)

    employment_type: str
    permission_profile: str = "BASIC"
    joined_date: date = Field(default_factory=date.today)

    designation: str | None = Field(default=None, max_length=120)
    department: str | None = Field(default=None, max_length=120)
    notes: str | None = Field(default=None, max_length=1000)

    salary: SalaryConfig
    overtime: OvertimeConfig = Field(default_factory=OvertimeConfig)
    allowances: AllowanceConfig = Field(default_factory=AllowanceConfig)
    working: WorkingConfig = Field(default_factory=WorkingConfig)
    permission_overrides: dict[str, bool] = Field(default_factory=dict)
    send_invitation: bool = True

    @model_validator(mode="after")
    def normalize(self):
        self.employment_type = self.employment_type.upper()
        self.permission_profile = self.permission_profile.upper()
        if self.employment_type not in EMPLOYMENT_TYPES:
            raise ValueError(
                f"employment_type must be one of: {', '.join(EMPLOYMENT_TYPES)}"
            )
        if self.permission_profile not in PERMISSION_PROFILES:
            raise ValueError(
                f"permission_profile must be one of: {', '.join(PERMISSION_PROFILES)}"
            )
        return self


class EmployeeUpdate(BaseModel):
    employment_type: str | None = None
    designation: str | None = Field(default=None, max_length=120)
    department: str | None = Field(default=None, max_length=120)
    notes: str | None = Field(default=None, max_length=1000)
    working: WorkingConfig | None = None

    @model_validator(mode="after")
    def normalize(self):
        if self.employment_type is not None:
            self.employment_type = self.employment_type.upper()
            if self.employment_type not in EMPLOYMENT_TYPES:
                raise ValueError(
                    f"employment_type must be one of: {', '.join(EMPLOYMENT_TYPES)}"
                )
        return self


class EmployeeCompensationUpdate(BaseModel):
    salary: SalaryConfig
    overtime: OvertimeConfig = Field(default_factory=OvertimeConfig)
    allowances: AllowanceConfig = Field(default_factory=AllowanceConfig)


class EmployeePermissionUpdate(BaseModel):
    permission_profile: str
    permission_overrides: dict[str, bool] = Field(default_factory=dict)

    @model_validator(mode="after")
    def normalize(self):
        self.permission_profile = self.permission_profile.upper()
        if self.permission_profile not in PERMISSION_PROFILES:
            raise ValueError(
                f"permission_profile must be one of: {', '.join(PERMISSION_PROFILES)}"
            )
        return self


class EmployeeResignRequest(BaseModel):
    resigned_date: date = Field(default_factory=date.today)
    reason: str | None = Field(default=None, max_length=1000)


class EmployeeStatusRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=1000)


class EmployeeRead(BaseModel):
    business_user_id: int
    user_id: int
    business_id: int
    name: str
    email: str
    phone: str | None = None
    nic: str | None = None
    dob: date | None = None
    bank_acc_no: str | None = None
    role: str
    employment_type: str | None = None
    permission_profile: str | None = None
    role_data: dict[str, Any]
    permission_overrides: dict[str, bool]
    effective_permissions: list[str]
    joined_date: date | None = None
    resigned_date: date | None = None
    status: str
    created_at: datetime
    updated_at: datetime


class EmployeeListRead(BaseModel):
    items: list[EmployeeRead]
    total: int
    skip: int
    limit: int


class EmployeeCreateResult(BaseModel):
    employee: EmployeeRead
    invitation_sent: bool
    login_method: str = "EMAIL_OTP"
    login_email: str
    message: str


class HRConfigRead(BaseModel):
    business_roles: list[str]
    employment_types: list[str]
    employment_type_defaults: dict[str, Any]
    pay_types: list[str]
    permission_profiles: dict[str, list[str]]
    assignable_permissions: list[str]
