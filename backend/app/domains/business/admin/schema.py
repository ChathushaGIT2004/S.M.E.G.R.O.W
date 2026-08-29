from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, EmailStr, Field, model_validator

from app.domains.hr.constants import BUSINESS_ROLES, EMPLOYMENT_TYPES
from app.core.platform_catalog import role_profile_names


class InvitationCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=60)
    role: str
    permission_profile: str | None = None
    permission_overrides: dict[str, bool] = Field(default_factory=dict)

    employment_type: str | None = None
    joined_date: date = Field(default_factory=date.today)
    designation: str | None = Field(default=None, max_length=120)
    department: str | None = Field(default=None, max_length=120)
    notes: str | None = Field(default=None, max_length=1000)

    pay_type: str | None = None
    basic_salary: Decimal | None = Field(default=None, ge=0)
    daily_rate: Decimal | None = Field(default=None, ge=0)
    hourly_rate: Decimal | None = Field(default=None, ge=0)
    overtime_rate: Decimal | None = Field(default=None, ge=0)
    transport_allowance: Decimal = Field(default=Decimal("0"), ge=0)
    meal_allowance: Decimal = Field(default=Decimal("0"), ge=0)
    attendance_allowance: Decimal = Field(default=Decimal("0"), ge=0)

    expires_in_days: int = Field(default=7, ge=1, le=30)

    @model_validator(mode="after")
    def normalize(self):
        self.name = self.name.strip()
        self.role = self.role.upper().strip()
        if self.role not in BUSINESS_ROLES:
            raise ValueError(f"role must be one of: {', '.join(BUSINESS_ROLES)}")
        if self.employment_type:
            self.employment_type = self.employment_type.upper().strip()
        if self.role == "EMPLOYEE":
            self.employment_type = self.employment_type or "FULL_TIME"
            if self.employment_type not in EMPLOYMENT_TYPES:
                raise ValueError("Invalid employment_type.")
            self.permission_profile = (self.permission_profile or "BASIC").upper().strip()
            if self.permission_profile not in (role_profile_names("EMPLOYEE") or ("BASIC", "SALES", "INVENTORY", "SALES_INVENTORY", "CASHIER", "FINANCE_ASSISTANT", "ACCOUNTANT", "MANAGER", "SUPERVISOR", "CUSTOM")):
                raise ValueError("Invalid employee permission_profile.")
        elif self.role == "PARTNER":
            self.employment_type = None
            self.permission_profile = (self.permission_profile or "OPERATIONAL_PARTNER").upper().strip()
            if self.permission_profile not in (role_profile_names("PARTNER") or ("OPERATIONAL_PARTNER", "FINANCIAL_PARTNER", "FULL_PARTNER", "CUSTOM")):
                raise ValueError("Invalid partner permission_profile.")
        else:
            self.employment_type = None
            self.permission_profile = None
            self.permission_overrides = {}
        if self.pay_type:
            self.pay_type = self.pay_type.upper().strip()
        return self


class MemberProfileUpdate(BaseModel):
    # Personal identity (name/email/phone/photo) belongs to My Account.
    # Business Administration may only edit the member's business/employment relationship.
    joined_date: date | None = None
    employment_type: str | None = None
    designation: str | None = Field(default=None, max_length=120)
    department: str | None = Field(default=None, max_length=120)
    notes: str | None = Field(default=None, max_length=1000)
    salary: dict[str, Any] | None = None
    overtime: dict[str, Any] | None = None
    allowances: dict[str, Any] | None = None
    working: dict[str, Any] | None = None

    @model_validator(mode="after")
    def normalize(self):
        if self.employment_type is not None:
            self.employment_type = self.employment_type.upper().strip()
            if self.employment_type not in EMPLOYMENT_TYPES:
                raise ValueError("Invalid employment_type.")
        return self


class MemberPermissionUpdate(BaseModel):
    permission_profile: str
    permission_overrides: dict[str, bool] = Field(default_factory=dict)


class MemberStatusRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=1000)




class BusinessDeleteRequest(BaseModel):
    confirmation_name: str = Field(min_length=1, max_length=255)
    reason: str | None = Field(default=None, max_length=1000)


class BusinessDeleteRead(BaseModel):
    business_id: int
    business_name: str
    status: str
    memberships_disabled: int

class TransferOwnershipRequest(BaseModel):
    target_business_user_id: int = Field(gt=0)


class MemberRead(BaseModel):
    business_user_id: int
    user_id: int
    business_id: int
    name: str
    email: str
    phone: str | None = None
    nic: str | None = None
    dob: date | None = None
    bank_acc_no: str | None = None
    profile_image_url: str | None = None
    role: str
    is_primary_owner: bool
    status: str
    employment_type: str | None = None
    permission_profile: str | None = None
    permission_overrides: dict[str, bool] = Field(default_factory=dict)
    effective_permissions: list[str] = Field(default_factory=list)
    role_data: dict[str, Any] = Field(default_factory=dict)
    joined_date: date | None = None
    resigned_date: date | None = None
    invited_by: int | None = None
    invited_at: datetime | None = None
    accepted_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class MemberListRead(BaseModel):
    items: list[MemberRead]
    total: int


class InvitationRead(BaseModel):
    invitation_id: int
    business_id: int
    business_user_id: int | None = None
    name: str
    email: str
    phone: str | None = None
    role: str
    permission_profile: str | None = None
    status: str
    expires_at: datetime
    accepted_at: datetime | None = None
    created_at: datetime
    invitation_url: str | None = None
    email_sent: bool | None = None


class InvitationListRead(BaseModel):
    items: list[InvitationRead]
    total: int


class AdminSummaryRead(BaseModel):
    team_members: int
    owners: int
    partners: int
    employees: int
    active: int
    suspended: int
    pending_invitations: int


class AdminConfigRead(BaseModel):
    roles: list[str]
    employment_types: list[str]
    employee_permission_profiles: dict[str, list[str]]
    partner_permission_profiles: dict[str, list[str]]
    assignable_employee_permissions: list[str]
    assignable_partner_permissions: list[str]


class ActivityRead(BaseModel):
    log_id: int
    actor_business_user_id: int | None = None
    actor_name: str | None = None
    action_type: str
    description: str | None = None
    entity_id: int | None = None
    new_value: dict[str, Any] | None = None
    created_at: datetime


class ActivityListRead(BaseModel):
    items: list[ActivityRead]
    total: int


class PublicInvitationRead(BaseModel):
    business_name: str
    business_logo_url: str | None = None
    invitee_name: str
    email: str
    role: str
    expires_at: datetime
    status: str
    already_accepted: bool = False


class PublicInvitationAcceptRead(BaseModel):
    business_name: str
    invitee_name: str
    email: str
    role: str
    login_method: str = "EMAIL_OTP"
    login_url: str
