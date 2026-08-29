from sqlalchemy import Boolean, Column, Integer, String, Text, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func
from app.core.base import Base


class Business(Base):
    __tablename__ = "businesses"

    business_id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    registration_no = Column(String(100), unique=True, nullable=True, index=True)
    address = Column(Text, nullable=True)
    contact_number = Column(String(30), nullable=True)
    email = Column(String(255), nullable=True)
    website = Column(String(255), nullable=True)
    industry = Column(String(150), nullable=True)

    # Business identity / document branding.
    legal_name = Column(String(255), nullable=True)
    tax_id = Column(String(100), nullable=True)
    currency = Column(String(10), default="LKR", nullable=False)
    logo_url = Column(String(1000), nullable=True)
    branding = Column(JSONB, nullable=True)
    invoice_settings = Column(JSONB, nullable=True)
    bank_details = Column(JSONB, nullable=True)

    # Consolidated per-business configuration. These replace one-row-per-business
    # settings/registration tables while keeping the posted ledgers and tax history
    # relational and auditable.
    accounting_config = Column(JSONB, nullable=False, default=dict, server_default="{}")
    tax_profile = Column(JSONB, nullable=False, default=dict, server_default="{}")

    # Opening financial position captured during business onboarding.
    # Kept on the business record so the guided setup does not require a
    # separate onboarding table. The posted opening journal remains the
    # authoritative accounting record.
    opening_financial_profile = Column(JSONB, nullable=True)
    opening_financial_setup_completed = Column(Boolean, default=False, nullable=False)
    opening_financial_setup_completed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    created_by = Column(Integer, ForeignKey("business_users.business_user_id", use_alter=True, name="fk_business_created_by", ondelete="SET NULL"), nullable=True)
    updated_by = Column(Integer, ForeignKey("business_users.business_user_id", use_alter=True, name="fk_business_updated_by", ondelete="SET NULL"), nullable=True)
    status = Column(String(50), default="active", nullable=False)
