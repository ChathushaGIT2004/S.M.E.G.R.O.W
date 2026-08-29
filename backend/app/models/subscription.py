from sqlalchemy import Boolean, Column, Date, DateTime, ForeignKey, Integer, String
from sqlalchemy.sql import func
from app.core.base import Base


class Subscription(Base):
    __tablename__ = "subscriptions"

    subscription_id = Column(Integer, primary_key=True, index=True)
    business_id = Column(Integer, ForeignKey("businesses.business_id", ondelete="CASCADE"), nullable=False, index=True)
    plan_id = Column(Integer, ForeignKey("subscription_plans.plan_id", ondelete="RESTRICT"), nullable=False, index=True)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=True)
    status = Column(String(50), nullable=False, index=True)

    # Billing lifecycle and checkout state. Kept on the existing subscription
    # record so no extra payment table is needed.
    billing_cycle = Column(String(20), nullable=False, default="MONTHLY", server_default="MONTHLY")
    next_billing_date = Column(Date, nullable=True, index=True)
    auto_renew = Column(Boolean, nullable=False, default=True, server_default="true")
    cancel_at_period_end = Column(Boolean, nullable=False, default=False, server_default="false", index=True)
    payment_status = Column(String(30), nullable=False, default="PAID", server_default="PAID", index=True)
    last_payment_transaction_id = Column(
        Integer,
        ForeignKey("financial_transactions.transaction_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    gateway_provider = Column(String(30), nullable=True, index=True)
    gateway_subscription_id = Column(String(100), nullable=True, unique=True, index=True)
    gateway_status = Column(String(40), nullable=True, index=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    created_by = Column(Integer, ForeignKey("business_users.business_user_id", ondelete="SET NULL"), nullable=True)
    updated_by = Column(Integer, ForeignKey("business_users.business_user_id", ondelete="SET NULL"), nullable=True)
