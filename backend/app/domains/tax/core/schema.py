from datetime import date
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field

from app.domains.tax.core.constants import BusinessActivity, SupplyTaxStatus, TaxDirection, VersionAction


class RegistrationCreate(BaseModel):
    business_id: int | None = None
    tax_code: str
    registration_number: Optional[str] = None
    registration_date: Optional[date] = None
    effective_from: date
    effective_to: Optional[date] = None
    filing_frequency: Optional[str] = None
    is_voluntary_registration: bool = False


class EligibilityRequest(BaseModel):
    business_id: int | None = None
    tax_code: str
    on_date: date
    quarterly_turnover: Decimal = Decimal("0")
    rolling_period_turnover: Decimal = Decimal("0")


class CalculateTaxRequest(BaseModel):
    business_id: int | None = None
    tax_code: str
    transaction_date: date
    amount: Decimal = Field(gt=0)
    reference_type: Optional[str] = None
    reference_id: Optional[int] = None
    tax_direction: TaxDirection = TaxDirection.OUTPUT
    tax_status: SupplyTaxStatus = SupplyTaxStatus.STANDARD
    business_activity: BusinessActivity = BusinessActivity.GENERAL
    is_tax_inclusive: bool = False
    assessment_only: bool = False
    quarterly_turnover: Decimal = Decimal("0")
    rolling_period_turnover: Decimal = Decimal("0")


class CandidateApproval(BaseModel):
    action: VersionAction
    tax_code: Optional[str] = None
    effective_from: Optional[date] = None
    effective_to: Optional[date] = None
    rate_percentage: Optional[Decimal] = None
    rule_type: Optional[str] = None
    business_activity: str = "GENERAL"
    threshold_quarterly: Optional[Decimal] = None
    threshold_rolling_period: Optional[Decimal] = None
    taxable_percentage: Optional[Decimal] = None
    rate_override_percentage: Optional[Decimal] = None
    reviewed_by: Optional[int] = None
    notes: Optional[str] = None


class CandidateReject(BaseModel):
    reviewed_by: Optional[int] = None
    notes: Optional[str] = None


class TaxPaymentPayRequest(BaseModel):
    amount: Decimal = Field(gt=0)
    payment_date: date
    payment_method: str = Field(default="BANK", min_length=1, max_length=50)
    description: Optional[str] = None
