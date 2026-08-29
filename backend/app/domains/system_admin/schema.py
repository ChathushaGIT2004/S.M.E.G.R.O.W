from typing import Any, Literal
from pydantic import BaseModel, EmailStr, Field


class AdminLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=200)


class AdminOtpVerifyRequest(BaseModel):
    challenge_id: int
    code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


class BusinessStatusUpdate(BaseModel):
    status: Literal["ACTIVE", "SUSPENDED"]
    reason: str | None = Field(default=None, max_length=500)


class AccountActionRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=500)


class PlanCreate(BaseModel):
    plan_name: str = Field(min_length=2, max_length=150)
    plan_description: str | None = None
    planfeatures: dict[str, Any] = Field(default_factory=dict)
    planpricing: dict[str, Any] = Field(default_factory=dict)
    is_active: bool = True


class PlanUpdate(BaseModel):
    plan_name: str | None = Field(default=None, min_length=2, max_length=150)
    plan_description: str | None = None
    planfeatures: dict[str, Any] | None = None
    planpricing: dict[str, Any] | None = None
    is_active: bool | None = None


class TaxCreate(BaseModel):
    tax_name: str = Field(min_length=2, max_length=120)
    tax_code: str = Field(min_length=2, max_length=30)
    tax_type: str = Field(min_length=2, max_length=50)
    description: str | None = None
    applicable_to: str | None = None


class TaxRateCreate(BaseModel):
    rate_percentage: float = Field(ge=0, le=100)
    effective_from: str
    notes: str | None = None


class CandidateReview(BaseModel):
    decision: Literal["APPROVED", "REJECTED", "DRAFT"]
    review_notes: str | None = Field(default=None, max_length=2000)


CatalogTagKind = Literal["FEATURE", "AI", "PERMISSION", "ROLE", "ROLE_PROFILE"]


class CatalogTagCreate(BaseModel):
    key: str = Field(min_length=1, max_length=120)
    label: str = Field(min_length=1, max_length=160)
    category: str | None = Field(default=None, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    active: bool = True
    value_type: str | None = Field(default=None, max_length=30)
    default: Any | None = None
    group: str | None = Field(default=None, max_length=50)
    roles: list[str] = Field(default_factory=list)
    role: str | None = Field(default=None, max_length=30)
    permissions: list[str] = Field(default_factory=list)


class CatalogTagUpdate(BaseModel):
    key: str | None = Field(default=None, min_length=1, max_length=120)
    label: str | None = Field(default=None, min_length=1, max_length=160)
    category: str | None = Field(default=None, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    active: bool | None = None
    value_type: str | None = Field(default=None, max_length=30)
    default: Any | None = None
    group: str | None = Field(default=None, max_length=50)
    roles: list[str] | None = None
    role: str | None = Field(default=None, max_length=30)
    permissions: list[str] | None = None
