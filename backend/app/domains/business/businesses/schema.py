from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.business_types import normalize_business_category


class _BusinessInputBase(BaseModel):
    @field_validator(
        "registration_no",
        "address",
        "contact_number",
        "website",
        "legal_name",
        "tax_id",
        mode="before",
        check_fields=False,
    )
    @classmethod
    def normalize_optional_text(cls, value):
        if value is None:
            return None
        if isinstance(value, str):
            value = value.strip()
            return value or None
        return value

    @field_validator("industry", mode="before", check_fields=False)
    @classmethod
    def normalize_industry(cls, value):
        if value is None:
            return None
        if isinstance(value, str) and not value.strip():
            return None
        return normalize_business_category(value, strict=True)

    @field_validator("email", mode="before", check_fields=False)
    @classmethod
    def normalize_optional_email(cls, value):
        # HTML forms commonly send an empty string for optional fields.
        # Treat blank/whitespace-only email as not supplied instead of
        # returning a FastAPI/Pydantic 422. Real malformed email addresses
        # are still rejected by EmailStr after this validator runs.
        if value is None:
            return None
        if isinstance(value, str):
            value = value.strip()
            return value or None
        return value

    @field_validator("currency", mode="before", check_fields=False)
    @classmethod
    def normalize_currency(cls, value):
        if value is None:
            return None
        if isinstance(value, str):
            value = value.strip().upper()
            return value or None
        return value


class BusinessCreate(_BusinessInputBase):
    name: str
    registration_no: str | None = None
    address: str | None = None
    contact_number: str | None = None
    email: EmailStr | None = None
    website: str | None = None
    industry: str | None = None
    legal_name: str | None = None
    tax_id: str | None = None
    currency: str = "LKR"
    status: str = "ACTIVE"

    @field_validator("name", mode="before")
    @classmethod
    def validate_name(cls, value):
        value = str(value or "").strip()
        if not value:
            raise ValueError("Business name is required.")
        return value


class BusinessUpdate(_BusinessInputBase):
    name: str | None = None
    registration_no: str | None = None
    address: str | None = None
    contact_number: str | None = None
    email: EmailStr | None = None
    website: str | None = None
    industry: str | None = None
    legal_name: str | None = None
    tax_id: str | None = None
    currency: str | None = None
    branding: dict[str, Any] | None = None
    invoice_settings: dict[str, Any] | None = None
    bank_details: dict[str, Any] | None = None
    status: str | None = None

    @field_validator("name", mode="before")
    @classmethod
    def validate_optional_name(cls, value):
        if value is None:
            return None
        value = str(value).strip()
        if not value:
            raise ValueError("Business name cannot be blank.")
        return value


class BusinessRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    business_id: int
    name: str
    registration_no: str | None = None
    address: str | None = None
    contact_number: str | None = None
    email: str | None = None
    website: str | None = None
    industry: str | None = None
    legal_name: str | None = None
    tax_id: str | None = None
    currency: str = "LKR"
    logo_url: str | None = None
    branding: dict[str, Any] | None = None
    invoice_settings: dict[str, Any] | None = None
    bank_details: dict[str, Any] | None = None
    opening_financial_profile: dict[str, Any] | None = None
    opening_financial_setup_completed: bool = False
    opening_financial_setup_completed_at: datetime | None = None

    created_at: datetime
    updated_at: datetime

    created_by: int | None = None
    updated_by: int | None = None
    status: str


class BusinessOwnerRead(BaseModel):
    business_user_id: int
    business_id: int
    user_id: int
    role: str
    status: str


class BusinessCreateResult(BaseModel):
    business: BusinessRead
    owner: BusinessOwnerRead
    session_token: str
    session_type: str
    expires_at: datetime
    next_action: str = "OPENING_FINANCIAL_SETUP"


class BusinessListRead(BaseModel):
    items: list[BusinessRead]
    total: int


OpeningAssetCategory = Literal["EQUIPMENT", "FURNITURE", "VEHICLE", "OTHER"]
OpeningLiabilityType = Literal["LOAN", "SUPPLIER_PAYABLE", "TAX_PAYABLE", "OTHER"]
BusinessStage = Literal["NEW", "EXISTING"]


class OpeningAssetInput(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    category: OpeningAssetCategory = "EQUIPMENT"
    current_value: Decimal = Field(gt=0)
    description: str | None = Field(default=None, max_length=500)


class OpeningLiabilityInput(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    liability_type: OpeningLiabilityType = "LOAN"
    outstanding_amount: Decimal = Field(gt=0)
    lender_or_payee: str | None = Field(default=None, max_length=255)
    interest_rate: Decimal | None = Field(default=None, ge=0)
    description: str | None = Field(default=None, max_length=500)


class BusinessOpeningFinancialSetup(BaseModel):
    business_stage: BusinessStage = "EXISTING"
    opening_date: date = Field(default_factory=date.today)
    cash_on_hand: Decimal = Field(default=Decimal("0"), ge=0)
    bank_balance: Decimal = Field(default=Decimal("0"), ge=0)
    inventory_value: Decimal = Field(default=Decimal("0"), ge=0)
    accounts_receivable: Decimal = Field(default=Decimal("0"), ge=0)
    owner_capital: Decimal = Field(default=Decimal("0"), ge=0)
    assets: list[OpeningAssetInput] = Field(default_factory=list, max_length=50)
    liabilities: list[OpeningLiabilityInput] = Field(default_factory=list, max_length=50)


class BusinessOpeningFinancialResult(BaseModel):
    opening_date: date
    total_assets: Decimal
    total_liabilities: Decimal
    owner_capital: Decimal
    calculated_owner_equity: Decimal
    retained_earnings_or_loss: Decimal
    opening_journal_id: int | None = None
    created_asset_ids: list[int] = Field(default_factory=list)
    created_loan_ids: list[int] = Field(default_factory=list)
    setup_completed: bool = True
