from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.financial_transaction import FinancialTransaction
from app.models.subscription import Subscription
from app.models.subscription_plan import SubscriptionPlan


class SubscriptionRepository:
    def plan(self, db: Session, plan_id: int):
        return db.get(SubscriptionPlan, plan_id)

    def active(self, db: Session, *, business_id: int, lock: bool = False):
        stmt = (
            select(Subscription)
            .where(Subscription.business_id == business_id, Subscription.status == "ACTIVE")
            .order_by(Subscription.subscription_id.desc())
        )
        if lock:
            stmt = stmt.with_for_update()
        return db.scalar(stmt)

    def get_for_business(self, db: Session, *, subscription_id: int, business_id: int, lock: bool = False):
        stmt = select(Subscription).where(
            Subscription.subscription_id == subscription_id,
            Subscription.business_id == business_id,
        )
        if lock:
            stmt = stmt.with_for_update()
        return db.scalar(stmt)

    def by_gateway_subscription(self, db: Session, *, gateway_subscription_id: str, lock: bool = False):
        stmt = select(Subscription).where(Subscription.gateway_subscription_id == gateway_subscription_id)
        if lock:
            stmt = stmt.with_for_update()
        return db.scalar(stmt)

    def list(self, db: Session, *, business_id: int):
        return list(db.scalars(select(Subscription).where(Subscription.business_id == business_id).order_by(Subscription.subscription_id.desc())).all())

    def payment_by_checkout(self, db: Session, *, checkout_id: str, business_id: int | None = None, lock: bool = False):
        stmt = select(FinancialTransaction).where(
            FinancialTransaction.transaction_type == "SUBSCRIPTION_PAYMENT",
            FinancialTransaction.transaction_data["checkout_id"].astext == checkout_id,
        )
        if business_id is not None:
            stmt = stmt.where(FinancialTransaction.business_id == business_id)
        if lock:
            stmt = stmt.with_for_update()
        return db.scalar(stmt)

    def payment_by_gateway_payment_id(self, db: Session, *, payment_id: str):
        return db.scalar(select(FinancialTransaction).where(
            FinancialTransaction.transaction_type == "SUBSCRIPTION_PAYMENT",
            FinancialTransaction.transaction_data["gateway_payment_id"].astext == payment_id,
        ))

    def payment(self, db: Session, *, transaction_id: int, business_id: int):
        return db.scalar(select(FinancialTransaction).where(
            FinancialTransaction.transaction_id == transaction_id,
            FinancialTransaction.business_id == business_id,
            FinancialTransaction.transaction_type == "SUBSCRIPTION_PAYMENT",
        ))

    def payment_history(self, db: Session, *, business_id: int):
        return list(db.scalars(select(FinancialTransaction).where(
            FinancialTransaction.business_id == business_id,
            FinancialTransaction.transaction_type == "SUBSCRIPTION_PAYMENT",
        ).order_by(FinancialTransaction.transaction_id.desc())).all())


repository = SubscriptionRepository()
