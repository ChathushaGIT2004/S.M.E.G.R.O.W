from sqlalchemy import Column, Date, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.sql import func
from app.core.base import Base


class Loan(Base):
    __tablename__ = "loans"

    loan_id = Column(Integer, primary_key=True, index=True)
    business_id = Column(Integer, ForeignKey("businesses.business_id", ondelete="CASCADE"), nullable=False, index=True)
    loan_name = Column(String(255), nullable=False, index=True)
    lender = Column(String(255), nullable=True)
    principal_amount = Column(Numeric(15, 2), nullable=False)
    outstanding_principal = Column(Numeric(15, 2), nullable=False)
    interest_rate = Column(Numeric(8, 4), nullable=True)
    start_date = Column(Date, nullable=False)
    term_months = Column(Integer, nullable=True)
    received_to = Column(String(20), nullable=False)
    notes = Column(Text, nullable=True)
    receipt_transaction_id = Column(Integer, ForeignKey("financial_transactions.transaction_id", ondelete="SET NULL"), nullable=True)
    status = Column(String(30), default="ACTIVE", nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    created_by = Column(Integer, ForeignKey("business_users.business_user_id", ondelete="SET NULL"), nullable=True)
    updated_by = Column(Integer, ForeignKey("business_users.business_user_id", ondelete="SET NULL"), nullable=True)
