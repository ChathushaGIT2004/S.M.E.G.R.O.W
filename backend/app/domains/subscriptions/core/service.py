from __future__ import annotations

import calendar
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.activity import write_activity
from app.core.api_response import APIResponse
from app.domains.reporting.notifications.service import service as notification_service
from .email_service import subscription_email_service
from app.models.financial_transaction import FinancialTransaction
from app.models.subscription import Subscription
from app.models.subscription_plan import SubscriptionPlan

from .repository import repository
from .schema import (
    CheckoutRead,
    CheckoutPaymentConfirm,
    PaymentRead,
    ReceiptRead,
    SubscriptionCancel,
    SubscriptionChangeCheckoutCreate,
    SubscriptionCheckoutCreate,
    SubscriptionCreate,
    SubscriptionOverview,
    SubscriptionRead,
    SubscriptionRenewCheckoutCreate,
)


class SubscriptionService:
    GATEWAY_NAME = "SMEGROW_SECUREPAY"

    def _plan(self, db: Session, plan_id: int) -> SubscriptionPlan:
        plan = repository.plan(db, plan_id)
        if plan is None:
            raise HTTPException(status_code=404, detail="Subscription plan not found.")
        return plan

    @staticmethod
    def _add_cycle(value: date, cycle: str) -> date:
        cycle = str(cycle or "MONTHLY").upper()
        if cycle == "ANNUAL":
            try:
                return value.replace(year=value.year + 1)
            except ValueError:
                return value.replace(year=value.year + 1, day=28)
        year = value.year + (1 if value.month == 12 else 0)
        month = 1 if value.month == 12 else value.month + 1
        day = min(value.day, calendar.monthrange(year, month)[1])
        return date(year, month, day)

    @staticmethod
    def _pricing(plan: SubscriptionPlan, billing_cycle: str) -> tuple[Decimal, str]:
        pricing = dict(plan.planpricing or {})
        cycle = str(billing_cycle or "MONTHLY").upper()
        currency = str(pricing.get("currency") or "LKR").upper()
        keys = (
            ["annual_lkr", "annual", "annual_price", "yearly_lkr", "yearly"]
            if cycle == "ANNUAL"
            else ["monthly_lkr", "monthly", "monthly_price"]
        )
        raw: Any = None
        for key in keys:
            if pricing.get(key) is not None:
                raw = pricing[key]
                break
        if raw is None:
            # FREE or legacy plans without pricing metadata remain usable.
            raw = 0 if "FREE" in str(plan.plan_name).upper() else pricing.get("price", 0)
        try:
            amount = Decimal(str(raw)).quantize(Decimal("0.01"))
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Invalid plan pricing configuration for {plan.plan_name}.") from exc
        if amount < 0:
            raise HTTPException(status_code=500, detail="Subscription price cannot be negative.")
        return amount, currency

    @staticmethod
    def _plan_payload(plan: SubscriptionPlan) -> dict[str, Any]:
        return {
            "plan_id": plan.plan_id,
            "plan_name": plan.plan_name,
            "plan_description": plan.plan_description,
            "planfeatures": plan.planfeatures or {},
            "planpricing": plan.planpricing or {},
        }

    def _finalize_scheduled_cancellation(self, db: Session, subscription: Subscription | None) -> Subscription | None:
        if (
            subscription
            and subscription.status == "ACTIVE"
            and subscription.cancel_at_period_end
            and subscription.next_billing_date
            and subscription.next_billing_date <= date.today()
        ):
            subscription.status = "CANCELLED"
            subscription.end_date = subscription.next_billing_date
            subscription.payment_status = "ENDED"
            db.commit()
            db.refresh(subscription)
        return subscription

    def current(self, db: Session, *, business_id: int):
        sub = self._finalize_scheduled_cancellation(db, repository.active(db, business_id=business_id))
        if not sub:
            return APIResponse(
                success=True,
                message="No active subscription.",
                data=SubscriptionOverview(subscription=None, plan=None, cancellation_note=None),
                error=None,
            )
        plan = self._plan(db, sub.plan_id)
        note = None
        if sub.cancel_at_period_end:
            note = f"Cancellation is scheduled for {sub.next_billing_date}. You can resume auto-renewal before then."
        return APIResponse(
            success=True,
            message="Current subscription retrieved successfully.",
            data=SubscriptionOverview(
                subscription=SubscriptionRead.model_validate(sub),
                plan=self._plan_payload(plan),
                cancellation_note=note,
            ),
            error=None,
        )

    def history(self, db: Session, *, business_id: int):
        return APIResponse(
            success=True,
            message="Subscription history retrieved successfully.",
            data=[SubscriptionRead.model_validate(x) for x in repository.list(db, business_id=business_id)],
            error=None,
        )

    def create(self, db: Session, *, payload: SubscriptionCreate, business_id: int, business_user_id: int, ip_address=None, device_info=None):
        """Compatibility activation endpoint for zero-cost plans only."""
        plan = self._plan(db, payload.plan_id)
        amount, _ = self._pricing(plan, payload.billing_cycle)
        if amount > 0:
            raise HTTPException(status_code=400, detail="Paid plans must be activated through subscription checkout.")
        if repository.active(db, business_id=business_id, lock=True):
            raise HTTPException(status_code=409, detail="Business already has an active subscription. Use change-plan checkout instead.")
        sub = Subscription(
            business_id=business_id,
            plan_id=payload.plan_id,
            start_date=payload.start_date,
            end_date=None,
            status="ACTIVE",
            billing_cycle=payload.billing_cycle,
            next_billing_date=None,
            auto_renew=False,
            cancel_at_period_end=False,
            payment_status="FREE",
            gateway_provider="SMEGROW",
            gateway_status="FREE",
            created_by=business_user_id,
            updated_by=business_user_id,
        )
        db.add(sub)
        db.flush()
        write_activity(
            db,
            business_id=business_id,
            business_user_id=business_user_id,
            module_type="SUBSCRIPTION",
            action_type="SUBSCRIPTION_FREE_ACTIVATE",
            description="Zero-cost subscription activated.",
            entity_id=sub.subscription_id,
            new_value={"plan_id": sub.plan_id, "billing_cycle": sub.billing_cycle},
            ip_address=ip_address,
            device_info=device_info,
        )
        notification_service.send_to_member(
            db,
            business_id=business_id,
            business_user_id=business_user_id,
            notification_type="SUBSCRIPTION_ACTIVE",
            title=f"{plan.plan_name} plan activated",
            message="Your SMEGROW subscription is active.",
            entity_type="SUBSCRIPTION",
            entity_id=sub.subscription_id,
        )
        db.commit()
        db.refresh(sub)
        email_result = subscription_email_service.send_subscribed(
            db, business_user_id=business_user_id, plan_name=str(plan.plan_name), billing_cycle=sub.billing_cycle,
            amount=0.0, currency=str((plan.planpricing or {}).get("currency") or "LKR"),
            receipt_number=None, next_billing_date=sub.next_billing_date, action="FREE",
        )
        return APIResponse(
            success=True, message=f"You're subscribed to {plan.plan_name}.",
            data={"subscription": SubscriptionRead.model_validate(sub).model_dump(), "email": email_result}, error=None,
        )

    def _new_checkout(
        self,
        db: Session,
        *,
        plan: SubscriptionPlan,
        billing_cycle: str,
        business_id: int,
        business_user_id: int,
        action: str,
        current_subscription_id: int | None,
        ip_address=None,
        device_info=None,
    ):
        amount, currency = self._pricing(plan, billing_cycle)
        checkout_id = f"SGW-{uuid4().hex[:20].upper()}"
        tx = FinancialTransaction(
            business_id=business_id,
            transaction_type="SUBSCRIPTION_PAYMENT",
            transaction_date=date.today(),
            transaction_method="CARD",
            transaction_amount=amount,
            transaction_purpose=f"{action.title()} subscription checkout for {plan.plan_name}",
            reference_type="SUBSCRIPTION_CHECKOUT",
            reference_id=current_subscription_id,
            description="SMEGROW subscription checkout.",
            transaction_data={
                "checkout_id": checkout_id,
                "gateway": self.GATEWAY_NAME,
                "gateway_state": "CREATED",
                "action": action,
                "target_plan_id": plan.plan_id,
                "target_plan_name": plan.plan_name,
                "current_subscription_id": current_subscription_id,
                "billing_cycle": billing_cycle,
                "currency": currency,
                "amount": float(amount),
            },
            status="PENDING",
            created_by=business_user_id,
            updated_by=business_user_id,
        )
        db.add(tx)
        db.flush()
        write_activity(
            db,
            business_id=business_id,
            business_user_id=business_user_id,
            module_type="SUBSCRIPTION",
            action_type="SUBSCRIPTION_CHECKOUT_CREATED",
            description=f"Subscription checkout created for {plan.plan_name}.",
            entity_id=tx.transaction_id,
            entity_type="SUBSCRIPTION_PAYMENT",
            new_value={"checkout_id": checkout_id, "action": action, "plan_id": plan.plan_id, "amount": float(amount), "currency": currency},
            ip_address=ip_address,
            device_info=device_info,
        )
        db.commit()
        db.refresh(tx)
        return APIResponse(success=True, message="Subscription checkout created.", data=self._checkout_read(tx), error=None)

    def checkout(self, db: Session, *, payload: SubscriptionCheckoutCreate, business_id: int, business_user_id: int, ip_address=None, device_info=None):
        plan = self._plan(db, payload.plan_id)
        current = repository.active(db, business_id=business_id)
        if current:
            raise HTTPException(status_code=409, detail="Business already has an active subscription. Use change-plan checkout.")
        return self._new_checkout(
            db,
            plan=plan,
            billing_cycle=payload.billing_cycle,
            business_id=business_id,
            business_user_id=business_user_id,
            action="ACTIVATE",
            current_subscription_id=None,
            ip_address=ip_address,
            device_info=device_info,
        )

    def change_checkout(self, db: Session, *, subscription_id: int, payload: SubscriptionChangeCheckoutCreate, business_id: int, business_user_id: int, ip_address=None, device_info=None):
        current = repository.get_for_business(db, subscription_id=subscription_id, business_id=business_id)
        if current is None:
            raise HTTPException(status_code=404, detail="Subscription not found.")
        if current.status != "ACTIVE":
            raise HTTPException(status_code=400, detail="Only ACTIVE subscriptions can change plan.")
        if current.plan_id == payload.plan_id and current.billing_cycle == payload.billing_cycle:
            raise HTTPException(status_code=400, detail="Choose a different plan or billing cycle.")
        plan = self._plan(db, payload.plan_id)
        return self._new_checkout(
            db,
            plan=plan,
            billing_cycle=payload.billing_cycle,
            business_id=business_id,
            business_user_id=business_user_id,
            action="CHANGE",
            current_subscription_id=current.subscription_id,
            ip_address=ip_address,
            device_info=device_info,
        )

    def change_free(self, db: Session, *, subscription_id: int, payload: SubscriptionChangeCheckoutCreate, business_id: int, business_user_id: int, ip_address=None, device_info=None):
        current = repository.get_for_business(db, subscription_id=subscription_id, business_id=business_id, lock=True)
        if current is None or current.status != "ACTIVE":
            raise HTTPException(status_code=400, detail="Only ACTIVE subscriptions can change plan.")
        plan = self._plan(db, payload.plan_id)
        amount, currency = self._pricing(plan, payload.billing_cycle)
        if amount != 0:
            raise HTTPException(status_code=400, detail="Paid plans must use subscription checkout.")
        today = date.today()
        current.status = "CHANGED"
        current.end_date = today
        current.auto_renew = False
        current.cancel_at_period_end = False
        current.gateway_status = "ENDED"
        current.updated_by = business_user_id
        sub = Subscription(
            business_id=business_id, plan_id=plan.plan_id, start_date=today, end_date=None, status="ACTIVE",
            billing_cycle=payload.billing_cycle, next_billing_date=None, auto_renew=False,
            cancel_at_period_end=False, payment_status="FREE", gateway_provider="SMEGROW", gateway_status="FREE",
            created_by=business_user_id, updated_by=business_user_id,
        )
        db.add(sub); db.flush()
        write_activity(
            db, business_id=business_id, business_user_id=business_user_id, module_type="SUBSCRIPTION",
            action_type="SUBSCRIPTION_CHANGE_PLAN", description=f"Plan changed to {plan.plan_name}.",
            entity_id=sub.subscription_id, new_value={"plan_id": plan.plan_id, "billing_cycle": payload.billing_cycle},
            ip_address=ip_address, device_info=device_info,
        )
        notification_service.send_to_member(
            db, business_id=business_id, business_user_id=business_user_id, notification_type="SUBSCRIPTION_ACTIVE",
            title=f"You're subscribed to {plan.plan_name}", message=f"Your SMEGROW {plan.plan_name} plan is active.",
            entity_type="SUBSCRIPTION", entity_id=sub.subscription_id,
        )
        db.commit(); db.refresh(sub)
        email_result = subscription_email_service.send_subscribed(
            db, business_user_id=business_user_id, plan_name=str(plan.plan_name), billing_cycle=sub.billing_cycle,
            amount=0.0, currency=currency, receipt_number=None, next_billing_date=None, action="FREE",
        )
        return APIResponse(
            success=True, message=f"You're subscribed to {plan.plan_name}.",
            data={"subscription": SubscriptionRead.model_validate(sub).model_dump(), "email": email_result}, error=None,
        )

    def renew_checkout(self, db: Session, *, subscription_id: int, payload: SubscriptionRenewCheckoutCreate, business_id: int, business_user_id: int, ip_address=None, device_info=None):
        current = repository.get_for_business(db, subscription_id=subscription_id, business_id=business_id)
        if current is None:
            raise HTTPException(status_code=404, detail="Subscription not found.")
        if current.status != "ACTIVE":
            raise HTTPException(status_code=400, detail="Only ACTIVE subscriptions can renew.")
        cycle = payload.billing_cycle or current.billing_cycle
        plan = self._plan(db, current.plan_id)
        return self._new_checkout(
            db,
            plan=plan,
            billing_cycle=cycle,
            business_id=business_id,
            business_user_id=business_user_id,
            action="RENEW",
            current_subscription_id=current.subscription_id,
            ip_address=ip_address,
            device_info=device_info,
        )

    def _checkout_read(self, tx: FinancialTransaction) -> CheckoutRead:
        data = dict(tx.transaction_data or {})
        return CheckoutRead(
            checkout_id=str(data.get("checkout_id")),
            transaction_id=tx.transaction_id,
            action=str(data.get("action") or "ACTIVATE"),
            status=tx.status,
            business_id=tx.business_id,
            target_plan_id=int(data.get("target_plan_id") or 0),
            target_plan_name=str(data.get("target_plan_name") or "Plan"),
            billing_cycle=str(data.get("billing_cycle") or "MONTHLY"),
            amount=float(tx.transaction_amount or 0),
            currency=str(data.get("currency") or "LKR"),
            current_subscription_id=data.get("current_subscription_id"),
            created_at=tx.created_at,
            gateway_state=str(data.get("gateway_state") or "CREATED"),
            provider=self.GATEWAY_NAME,
        )

    def checkout_status(self, db: Session, *, checkout_id: str, business_id: int):
        tx = repository.payment_by_checkout(db, checkout_id=checkout_id, business_id=business_id)
        if tx is None:
            raise HTTPException(status_code=404, detail="Checkout not found.")
        return APIResponse(success=True, message="Checkout retrieved.", data=self._checkout_read(tx), error=None)

    def complete_checkout(self, db: Session, *, checkout_id: str, payload: CheckoutPaymentConfirm, business_id: int, business_user_id: int, ip_address=None, device_info=None):
        tx = repository.payment_by_checkout(db, checkout_id=checkout_id, business_id=business_id, lock=True)
        if tx is None:
            # Give a useful onboarding error without weakening business isolation.
            # Checkout IDs are random, but we still never allow a checkout that
            # belongs to another business to be completed from this session.
            existing = repository.payment_by_checkout(db, checkout_id=checkout_id, business_id=None, lock=False)
            if existing is not None and existing.business_id != business_id:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        "This checkout belongs to a different business session. "
                        "Return to the business that created the checkout and start payment again."
                    ),
                )
            raise HTTPException(
                status_code=404,
                detail="Checkout not found or no longer available. Return to Choose Plan and start a new checkout.",
            )
        if tx.status != "PENDING":
            raise HTTPException(status_code=409, detail=f"Checkout is already {tx.status}.")

        data = dict(tx.transaction_data or {})
        now = datetime.now(timezone.utc)
        brand = str(payload.payment_brand or "CARD").upper().strip()
        payment_method = f"{brand} •••• {payload.card_last4}"
        data.update({
            "payment_method": payment_method,
            "cardholder_name": payload.cardholder_name.strip(),
            "card_last4": payload.card_last4,
            "processed_at": now.isoformat(),
        })

        target_plan_id = int(data.get("target_plan_id") or 0)
        plan = self._plan(db, target_plan_id)
        action = str(data.get("action") or "ACTIVATE").upper()
        cycle = str(data.get("billing_cycle") or "MONTHLY").upper()
        source_id = data.get("current_subscription_id")
        today = date.today()
        receipt = f"SME-{today.strftime('%Y%m%d')}-{tx.transaction_id:06d}"
        sub: Subscription

        if action == "ACTIVATE":
            if repository.active(db, business_id=business_id, lock=True):
                raise HTTPException(status_code=409, detail="An active subscription now exists; checkout cannot be applied.")
            sub = Subscription(
                business_id=business_id, plan_id=plan.plan_id, start_date=today, end_date=None, status="ACTIVE",
                billing_cycle=cycle, next_billing_date=self._add_cycle(today, cycle), auto_renew=True,
                cancel_at_period_end=False, payment_status="PAID", gateway_provider=self.GATEWAY_NAME,
                gateway_status="ACTIVE", created_by=business_user_id, updated_by=business_user_id,
            )
            db.add(sub); db.flush()
            action_type = "SUBSCRIPTION_ACTIVATED_AFTER_PAYMENT"
            description = f"{plan.plan_name} activated after payment confirmation."
        elif action == "CHANGE":
            current = repository.get_for_business(db, subscription_id=int(source_id or 0), business_id=business_id, lock=True)
            if current is None or current.status != "ACTIVE":
                raise HTTPException(status_code=409, detail="The source subscription is no longer active; checkout cannot be applied.")
            current.status = "CHANGED"
            current.end_date = today
            current.auto_renew = False
            current.cancel_at_period_end = False
            current.gateway_status = "ENDED"
            current.updated_by = business_user_id
            sub = Subscription(
                business_id=business_id, plan_id=plan.plan_id, start_date=today, end_date=None, status="ACTIVE",
                billing_cycle=cycle, next_billing_date=self._add_cycle(today, cycle), auto_renew=True,
                cancel_at_period_end=False, payment_status="PAID", gateway_provider=self.GATEWAY_NAME,
                gateway_status="ACTIVE", created_by=business_user_id, updated_by=business_user_id,
            )
            db.add(sub); db.flush()
            action_type = "SUBSCRIPTION_CHANGE_PLAN"
            description = f"Plan changed to {plan.plan_name} after payment confirmation."
        elif action == "RENEW":
            sub = repository.get_for_business(db, subscription_id=int(source_id or 0), business_id=business_id, lock=True)
            if sub is None or sub.status != "ACTIVE":
                raise HTTPException(status_code=409, detail="Subscription is no longer active; renewal cannot be applied.")
            base = sub.next_billing_date if sub.next_billing_date and sub.next_billing_date > today else today
            sub.billing_cycle = cycle
            sub.next_billing_date = self._add_cycle(base, cycle)
            sub.payment_status = "PAID"
            sub.auto_renew = True
            sub.cancel_at_period_end = False
            sub.gateway_provider = self.GATEWAY_NAME
            sub.gateway_status = "ACTIVE"
            sub.updated_by = business_user_id
            action_type = "SUBSCRIPTION_RENEWED"
            description = f"{plan.plan_name} renewed after payment confirmation."
        else:
            raise HTTPException(status_code=400, detail="Unsupported checkout action.")

        tx.status = "COMPLETED"
        tx.reference_type = "SUBSCRIPTION"
        tx.reference_id = sub.subscription_id
        tx.transaction_method = payment_method
        tx.updated_by = business_user_id
        data.update({
            "gateway_state": "PAID",
            "gateway": self.GATEWAY_NAME,
            "paid_at": now.isoformat(),
            "receipt_number": receipt,
            "subscription_id": sub.subscription_id,
            "payment_method": payment_method,
        })
        tx.transaction_data = data
        sub.last_payment_transaction_id = tx.transaction_id

        write_activity(
            db, business_id=business_id, business_user_id=business_user_id, module_type="SUBSCRIPTION",
            action_type=action_type, description=description, entity_id=sub.subscription_id,
            new_value={"plan_id": plan.plan_id, "billing_cycle": cycle, "payment_transaction_id": tx.transaction_id, "receipt": receipt},
            ip_address=ip_address, device_info=device_info,
        )
        notification_service.send_to_member(
            db, business_id=business_id, business_user_id=business_user_id, notification_type="SUBSCRIPTION_ACTIVE",
            title=f"You're subscribed to {plan.plan_name}",
            message=f"Your SMEGROW {plan.plan_name} plan is active. Receipt {receipt}. Next billing date: {sub.next_billing_date}.",
            entity_type="SUBSCRIPTION", entity_id=sub.subscription_id,
        )
        db.commit(); db.refresh(tx); db.refresh(sub)

        email_result = subscription_email_service.send_subscribed(
            db, business_user_id=business_user_id, plan_name=str(plan.plan_name), billing_cycle=cycle,
            amount=float(tx.transaction_amount or 0), currency=str(data.get("currency") or "LKR"),
            receipt_number=receipt, next_billing_date=sub.next_billing_date, action=action,
        )
        return APIResponse(
            success=True,
            message=f"You're subscribed to {plan.plan_name}.",
            data={
                "checkout": self._checkout_read(tx).model_dump(),
                "subscription": SubscriptionRead.model_validate(sub).model_dump(),
                "email": email_result,
            },
            error=None,
        )

    def cancel_checkout(self, db: Session, *, checkout_id: str, business_id: int, business_user_id: int, ip_address=None, device_info=None):
        tx = repository.payment_by_checkout(db, checkout_id=checkout_id, business_id=business_id, lock=True)
        if tx is None:
            raise HTTPException(status_code=404, detail="Checkout not found.")
        if tx.status != "PENDING":
            raise HTTPException(status_code=409, detail=f"Checkout is already {tx.status}.")
        data = dict(tx.transaction_data or {})
        data["gateway_state"] = "CANCELLED"
        data["processed_at"] = datetime.now(timezone.utc).isoformat()
        tx.status = "CANCELLED"
        tx.updated_by = business_user_id
        tx.transaction_data = data
        write_activity(
            db, business_id=business_id, business_user_id=business_user_id, module_type="SUBSCRIPTION",
            action_type="SUBSCRIPTION_CHECKOUT_CANCELLED", description="Subscription checkout cancelled before payment.",
            entity_id=tx.transaction_id, entity_type="SUBSCRIPTION_PAYMENT", new_value={"checkout_id": checkout_id},
            ip_address=ip_address, device_info=device_info,
        )
        db.commit(); db.refresh(tx)
        return APIResponse(success=True, message="Checkout cancelled.", data=self._checkout_read(tx), error=None)

    def cancel(self, db: Session, *, subscription_id: int, payload: SubscriptionCancel, business_id: int, business_user_id: int, ip_address=None, device_info=None):
        sub = repository.get_for_business(db, subscription_id=subscription_id, business_id=business_id, lock=True)
        if sub is None:
            raise HTTPException(status_code=404, detail="Subscription not found.")
        if sub.status != "ACTIVE":
            raise HTTPException(status_code=400, detail="Only ACTIVE subscriptions can be cancelled.")

        old = {"status": sub.status, "auto_renew": sub.auto_renew, "cancel_at_period_end": sub.cancel_at_period_end, "next_billing_date": str(sub.next_billing_date) if sub.next_billing_date else None}
        if payload.mode == "END_OF_PERIOD":
            sub.auto_renew = False
            sub.cancel_at_period_end = True
            sub.end_date = sub.next_billing_date
            message = f"Subscription will end on {sub.next_billing_date}."
            action = "SUBSCRIPTION_CANCEL_SCHEDULED"
        else:
            sub.status = "CANCELLED"
            sub.end_date = date.today()
            sub.auto_renew = False
            sub.cancel_at_period_end = False
            sub.payment_status = "ENDED"
            message = "Subscription cancelled immediately."
            action = "SUBSCRIPTION_CANCEL"
        sub.updated_by = business_user_id
        write_activity(db, business_id=business_id, business_user_id=business_user_id, module_type="SUBSCRIPTION", action_type=action, description=message, entity_id=sub.subscription_id, old_value=old, new_value={"status": sub.status, "end_date": str(sub.end_date) if sub.end_date else None, "mode": payload.mode, "reason": payload.reason}, ip_address=ip_address, device_info=device_info)
        notification_service.send_to_member(db, business_id=business_id, business_user_id=business_user_id, notification_type="SUBSCRIPTION_CANCELLED" if payload.mode == "IMMEDIATE" else "SUBSCRIPTION_CANCEL_SCHEDULED", title="Subscription cancellation updated", message=message, entity_type="SUBSCRIPTION", entity_id=sub.subscription_id, severity="MEDIUM")
        db.commit(); db.refresh(sub)
        return APIResponse(success=True, message=message, data=SubscriptionRead.model_validate(sub), error=None)

    def resume(self, db: Session, *, subscription_id: int, business_id: int, business_user_id: int, ip_address=None, device_info=None):
        sub = repository.get_for_business(db, subscription_id=subscription_id, business_id=business_id, lock=True)
        if sub is None:
            raise HTTPException(status_code=404, detail="Subscription not found.")
        if sub.status != "ACTIVE" or not sub.cancel_at_period_end:
            raise HTTPException(status_code=400, detail="Only a scheduled cancellation can be resumed.")
        sub.auto_renew = True
        sub.cancel_at_period_end = False
        sub.end_date = None
        sub.updated_by = business_user_id
        write_activity(db, business_id=business_id, business_user_id=business_user_id, module_type="SUBSCRIPTION", action_type="SUBSCRIPTION_CANCELLATION_RESUMED", description="Scheduled cancellation removed and auto-renewal resumed.", entity_id=sub.subscription_id, ip_address=ip_address, device_info=device_info)
        notification_service.send_to_member(db, business_id=business_id, business_user_id=business_user_id, notification_type="SUBSCRIPTION_RESUMED", title="Auto-renewal resumed", message=f"Your subscription remains active. Next billing date: {sub.next_billing_date}.", entity_type="SUBSCRIPTION", entity_id=sub.subscription_id)
        db.commit(); db.refresh(sub)
        return APIResponse(success=True, message="Scheduled cancellation removed.", data=SubscriptionRead.model_validate(sub), error=None)

    def payments(self, db: Session, *, business_id: int):
        rows = [self._payment_read(x) for x in repository.payment_history(db, business_id=business_id)]
        return APIResponse(success=True, message="Subscription payment history retrieved.", data=rows, error=None)

    def _payment_read(self, tx: FinancialTransaction) -> PaymentRead:
        data = dict(tx.transaction_data or {})
        return PaymentRead(
            transaction_id=tx.transaction_id,
            transaction_date=tx.transaction_date,
            amount=float(tx.transaction_amount or 0),
            method=tx.transaction_method,
            status=tx.status,
            reference_id=tx.reference_id,
            checkout_id=data.get("checkout_id"),
            action=data.get("action"),
            plan_id=data.get("target_plan_id"),
            plan_name=data.get("target_plan_name"),
            billing_cycle=data.get("billing_cycle"),
            currency=str(data.get("currency") or "LKR"),
            gateway_state=data.get("gateway_state"),
            receipt_number=data.get("receipt_number"),
            failure_code=data.get("failure_code"),
            failure_message=data.get("failure_message"),
            created_at=tx.created_at,
        )

    def receipt(self, db: Session, *, transaction_id: int, business_id: int):
        tx = repository.payment(db, transaction_id=transaction_id, business_id=business_id)
        if tx is None:
            raise HTTPException(status_code=404, detail="Subscription payment not found.")
        if tx.status != "COMPLETED":
            raise HTTPException(status_code=400, detail="A receipt is available only for completed payments.")
        data = dict(tx.transaction_data or {})
        receipt = ReceiptRead(
            receipt_number=str(data.get("receipt_number") or f"SGR-{tx.transaction_id}"),
            transaction_id=tx.transaction_id,
            paid_at=data.get("paid_at"),
            business_id=business_id,
            subscription_id=data.get("subscription_id") or tx.reference_id,
            plan_name=str(data.get("target_plan_name") or "Subscription"),
            billing_cycle=str(data.get("billing_cycle") or "MONTHLY"),
            amount=float(tx.transaction_amount or 0),
            currency=str(data.get("currency") or "LKR"),
            payment_method=str(data.get("payment_method") or tx.transaction_method),
            gateway="SMEGROW SecurePay",
        )
        return APIResponse(success=True, message="Receipt retrieved.", data=receipt, error=None)


service = SubscriptionService()
