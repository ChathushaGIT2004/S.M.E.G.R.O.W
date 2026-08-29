"""All SMEGROW tax-related SQLAlchemy models.

This file intentionally owns every tax table so the tax domain has one model
entry point. Existing table names are preserved; moving the Python classes here
does not rename database tables.
"""

from datetime import date, datetime
from dataclasses import dataclass

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.sql import func

from app.core.base import Base


class Tax(Base):
    __tablename__ = "taxes"

    tax_id = Column(Integer, primary_key=True, index=True)
    tax_name = Column(String(120), nullable=False)
    tax_code = Column(String(30), unique=True, nullable=False, index=True)
    tax_type = Column(String(50), nullable=False, index=True)
    description = Column(Text, nullable=True)
    applicable_to = Column(String(120), nullable=True)
    is_active = Column(Boolean, default=True, server_default="true", nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    created_by = Column(Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True)


class TaxRateVersion(Base):
    __tablename__ = "tax_rate_versions"

    tax_rate_id = Column(Integer, primary_key=True, index=True)
    tax_id = Column(Integer, ForeignKey("taxes.tax_id", ondelete="CASCADE"), nullable=False, index=True)
    rate_percentage = Column(Numeric(10, 4), nullable=False)
    effective_from = Column(Date, nullable=False, index=True)
    effective_to = Column(Date, nullable=True, index=True)
    is_active = Column(Boolean, default=True, server_default="true", nullable=False, index=True)
    is_current = Column(Boolean, default=True, server_default="true", nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    created_by = Column(Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True)


class TaxPaymentRecord(Base):
    __tablename__ = "tax_payment_records"

    record_id = Column(Integer, primary_key=True, index=True)
    business_id = Column(Integer, ForeignKey("businesses.business_id", ondelete="CASCADE"), nullable=False, index=True)
    tax_id = Column(Integer, ForeignKey("taxes.tax_id", ondelete="RESTRICT"), nullable=False, index=True)
    tax_rate_id = Column(Integer, ForeignKey("tax_rate_versions.tax_rate_id", ondelete="RESTRICT"), nullable=True, index=True)

    period_start = Column(Date, nullable=False)
    period_end = Column(Date, nullable=False)
    amount_due = Column(Numeric(18, 2), default=0, nullable=False)
    amount_paid = Column(Numeric(18, 2), default=0, nullable=False)
    due_date = Column(Date, nullable=True)
    payment_date = Column(Date, nullable=True)
    status = Column(String(30), default="DUE", server_default="DUE", nullable=False, index=True)
    auto_generated = Column(Boolean, default=True, server_default="true", nullable=False)
    paid_transaction_id = Column(Integer, ForeignKey("financial_transactions.transaction_id", ondelete="SET NULL"), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    created_by = Column(Integer, ForeignKey("business_users.business_user_id", ondelete="SET NULL"), nullable=True)
    updated_by = Column(Integer, ForeignKey("business_users.business_user_id", ondelete="SET NULL"), nullable=True)


class TaxRuleVersion(Base):
    __tablename__ = "tax_rule_versions"
    __table_args__ = (
        UniqueConstraint(
            "tax_id",
            "rule_type",
            "business_activity",
            "effective_from",
            name="uq_tax_rule_version",
        ),
    )

    rule_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    tax_id = Column(Integer, nullable=False, index=True)
    rule_type = Column(String(50), nullable=False, index=True)
    business_activity = Column(String(50), nullable=False, default="GENERAL", index=True)
    entity_type = Column(String(50), nullable=True, index=True)

    threshold_quarterly = Column(Numeric(18, 2), nullable=True)
    threshold_rolling_period = Column(Numeric(18, 2), nullable=True)
    taxable_percentage = Column(Numeric(10, 4), nullable=True)
    rate_override_percentage = Column(Numeric(10, 4), nullable=True)

    effective_from = Column(Date, nullable=False, index=True)
    effective_to = Column(Date, nullable=True, index=True)
    is_active = Column(Boolean, nullable=False, default=True, index=True)

    notes = Column(Text, nullable=True)
    source_url = Column(Text, nullable=True)
    source_title = Column(Text, nullable=True)
    source_reference = Column(String(120), nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


@dataclass
class BusinessTaxRegistration:
    registration_id: int
    business_id: int
    tax_id: int
    registration_number: str | None = None
    registration_date: date | None = None
    effective_from: date | None = None
    effective_to: date | None = None
    filing_frequency: str | None = None
    is_voluntary_registration: bool = False
    status: str = "ACTIVE"
    created_at: datetime | None = None
    updated_at: datetime | None = None

    def to_dict(self):
        return {
            "registration_id": self.registration_id,
            "business_id": self.business_id,
            "tax_id": self.tax_id,
            "registration_number": self.registration_number,
            "registration_date": self.registration_date,
            "effective_from": self.effective_from,
            "effective_to": self.effective_to,
            "filing_frequency": self.filing_frequency,
            "is_voluntary_registration": self.is_voluntary_registration,
            "status": self.status,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


class TaxCalculation(Base):
    __tablename__ = "tax_calculations"

    calculation_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    business_id = Column(Integer, nullable=False, index=True)
    tax_id = Column(Integer, nullable=False, index=True)
    tax_rate_id = Column(Integer, nullable=True, index=True)
    rule_id = Column(Integer, nullable=True, index=True)

    reference_type = Column(String(50), nullable=True, index=True)
    reference_id = Column(Integer, nullable=True, index=True)
    transaction_date = Column(Date, nullable=False, index=True)

    tax_direction = Column(String(20), nullable=False, index=True)
    tax_status = Column(String(30), nullable=False, default="STANDARD")
    business_activity = Column(String(50), nullable=True)

    gross_amount = Column(Numeric(18, 2), nullable=False, default=0)
    taxable_amount = Column(Numeric(18, 2), nullable=False, default=0)
    taxable_percentage = Column(Numeric(10, 4), nullable=False, default=100)
    rate_percentage = Column(Numeric(10, 4), nullable=False, default=0)
    tax_amount = Column(Numeric(18, 2), nullable=False, default=0)

    status = Column(String(20), nullable=False, default="CALCULATED", index=True)
    is_assessment_only = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


@dataclass
class TaxUpdateSource:
    source_id: int
    name: str
    url: str
    source_type: str = "WEB_PAGE"
    is_official: bool = True
    is_active: bool = True
    last_content_hash: str | None = None
    last_checked_at: datetime | None = None
    created_at: datetime | None = None

    def to_dict(self):
        return {
            "source_id": self.source_id, "name": self.name, "source_type": self.source_type,
            "url": self.url, "is_official": self.is_official, "is_active": self.is_active,
            "last_content_hash": self.last_content_hash, "last_checked_at": self.last_checked_at,
            "created_at": self.created_at,
        }


class TaxUpdateCandidate(Base):
    __tablename__ = "tax_update_candidates"

    candidate_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    source_id = Column(Integer, nullable=False, index=True)
    tax_code = Column(String(30), nullable=True, index=True)
    source_url = Column(Text, nullable=False)
    document_title = Column(Text, nullable=False)
    published_date = Column(Date, nullable=True)
    content_hash = Column(String(64), nullable=False, unique=True, index=True)
    extracted_payload = Column(JSON, nullable=True)

    status = Column(String(30), nullable=False, default="PENDING_REVIEW", index=True)
    detected_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    reviewed_at = Column(DateTime, nullable=True)
    reviewed_by = Column(Integer, nullable=True)
    review_notes = Column(Text, nullable=True)


__all__ = [
    "Tax",
    "TaxRateVersion",
    "TaxPaymentRecord",
    "TaxRuleVersion",
    "BusinessTaxRegistration",
    "TaxCalculation",
    "TaxUpdateSource",
    "TaxUpdateCandidate",
]
