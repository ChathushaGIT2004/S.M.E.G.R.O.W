from sqlalchemy import Column, Date, DateTime, ForeignKey, Integer, Numeric, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func

from app.core.base import Base


class Payroll(Base):
    __tablename__ = "payrolls"

    payroll_id = Column(Integer, primary_key=True, index=True)
    business_id = Column(
        Integer,
        ForeignKey("businesses.business_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    business_user_id = Column(
        Integer,
        ForeignKey("business_users.business_user_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    payperiod_start_date = Column(Date, nullable=False)
    payperiod_end_date = Column(Date, nullable=False)
    basic_pay = Column(Numeric(12, 2), default=0, nullable=False)
    overtime_pay = Column(Numeric(12, 2), default=0, nullable=False)
    attendance_pay = Column(Numeric(12, 2), default=0, nullable=False)
    bonus_pay = Column(Numeric(12, 2), default=0, nullable=False)
    commission_pay = Column(Numeric(12, 2), default=0, nullable=False)
    deduction_pay = Column(Numeric(12, 2), default=0, nullable=False)
    total_pay = Column(Numeric(12, 2), default=0, nullable=False)

    # Historical snapshot of the calculation rules/components used for this run.
    # Current salary settings remain in BusinessUser.role_data.
    payroll_data = Column(JSONB, nullable=False, default=dict, server_default="{}")

    generated_by = Column(
        Integer,
        ForeignKey("business_users.business_user_id", ondelete="SET NULL"),
        nullable=True,
    )
    approved_by = Column(
        Integer,
        ForeignKey("business_users.business_user_id", ondelete="SET NULL"),
        nullable=True,
    )
    generated_date = Column(Date, nullable=False)
    payment_date = Column(Date, nullable=True)
    paid_transaction_id = Column(
        Integer,
        ForeignKey("financial_transactions.transaction_id", ondelete="SET NULL"),
        nullable=True,
    )
    status = Column(String(30), default="DRAFT", server_default="DRAFT", nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
