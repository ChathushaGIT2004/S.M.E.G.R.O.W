from sqlalchemy import Column, Date, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.sql import func
from sqlalchemy.dialects.postgresql import JSONB
from app.core.base import Base


class FinancialTransaction(Base):
    __tablename__ = "financial_transactions"

    transaction_id = Column(Integer, primary_key=True, index=True)
    business_id = Column(Integer, ForeignKey("businesses.business_id", ondelete="CASCADE"), nullable=False, index=True)
    transaction_type = Column(String(50), nullable=False, index=True)
    transaction_date = Column(Date, nullable=False, index=True)
    transaction_method = Column(String(50), nullable=False)
    transaction_amount = Column(Numeric(14, 2), nullable=False)
    transaction_purpose = Column(String(255), nullable=True)
    reference_type = Column(String(50), nullable=True, index=True)
    reference_id = Column(Integer, nullable=True, index=True)
    description = Column(Text, nullable=True)
    # Domain-specific detail payload (capital, loan payment, etc.)
    transaction_data = Column(JSONB, nullable=False, default=dict, server_default="{}")
    status = Column(String(30), default="COMPLETED", nullable=False, index=True)
    reversal_of_transaction_id = Column(Integer, ForeignKey("financial_transactions.transaction_id", ondelete="SET NULL"), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    created_by = Column(Integer, ForeignKey("business_users.business_user_id", ondelete="SET NULL"), nullable=True)
    updated_by = Column(Integer, ForeignKey("business_users.business_user_id", ondelete="SET NULL"), nullable=True)
