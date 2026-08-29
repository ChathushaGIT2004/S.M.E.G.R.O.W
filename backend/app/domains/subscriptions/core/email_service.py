from __future__ import annotations

import logging
from email.message import EmailMessage

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.smtp_service import smtp_delivery_service
from app.models.business import Business
from app.models.business_user import BusinessUser
from app.models.user import User

logger = logging.getLogger(__name__)


class SubscriptionEmailService:
    """Subscription confirmation email delivery.

    Email delivery is best-effort after the subscription transaction commits.
    A temporary SMTP problem must never roll back a successfully completed
    checkout or plan change.
    """

    @staticmethod
    def _recipient(db: Session, business_user_id: int) -> tuple[str | None, str, str]:
        member = db.get(BusinessUser, business_user_id)
        user = db.get(User, member.user_id) if member else None
        business = db.get(Business, member.business_id) if member else None
        email = str(user.email).strip() if user and user.email else None
        name = str(user.name or "Business Owner").strip() if user else "Business Owner"
        business_name = str(business.name or "your business").strip() if business else "your business"
        return email, name, business_name

    def send_subscribed(
        self,
        db: Session,
        *,
        business_user_id: int,
        plan_name: str,
        billing_cycle: str,
        amount: float,
        currency: str,
        receipt_number: str | None,
        next_billing_date,
        action: str,
    ) -> dict[str, object]:
        email, name, business_name = self._recipient(db, business_user_id)
        if not email:
            return {"sent": False, "to": None, "reason": "No email address is available for the business owner."}

        action_label = {
            "ACTIVATE": "subscribed",
            "CHANGE": "subscription updated",
            "RENEW": "subscription renewed",
            "FREE": "subscribed",
        }.get(str(action).upper(), "subscription updated")

        subject = f"You're subscribed to SMEGROW {plan_name}"
        message = EmailMessage()
        message["Subject"] = subject
        message["From"] = settings.SMTP_FROM_EMAIL or settings.SMTP_USERNAME
        message["To"] = email
        message.set_content(
            f"Hello {name},\n\n"
            f"Your SMEGROW subscription for {business_name} has been successfully {action_label}.\n\n"
            f"Plan: {plan_name}\n"
            f"Billing cycle: {str(billing_cycle).title()}\n"
            f"Amount: {currency} {amount:,.2f}\n"
            f"Receipt: {receipt_number or 'N/A'}\n"
            f"Next billing date: {next_billing_date or 'N/A'}\n\n"
            "You can manage, change or cancel your subscription at any time from "
            "Business Administration > Subscription.\n\n"
            "Thank you for using SMEGROW."
        )
        message.add_alternative(
            f"""
            <html><body style="font-family:Arial,sans-serif;color:#18212f;line-height:1.55">
              <div style="max-width:620px;margin:auto;padding:28px">
                <h2 style="margin-bottom:6px">You're subscribed to {plan_name}</h2>
                <p>Hello {name},</p>
                <p>Your SMEGROW subscription for <strong>{business_name}</strong> has been successfully {action_label}.</p>
                <div style="background:#f5f7fa;border-radius:12px;padding:18px;margin:20px 0">
                  <div><strong>Plan:</strong> {plan_name}</div>
                  <div><strong>Billing cycle:</strong> {str(billing_cycle).title()}</div>
                  <div><strong>Amount:</strong> {currency} {amount:,.2f}</div>
                  <div><strong>Receipt:</strong> {receipt_number or 'N/A'}</div>
                  <div><strong>Next billing date:</strong> {next_billing_date or 'N/A'}</div>
                </div>
                <p>You can manage, change or cancel your plan at any time from <strong>Business Administration → Subscription</strong>.</p>
                <p>Thank you for using SMEGROW.</p>
              </div>
            </body></html>
            """,
            subtype="html",
        )

        try:
            smtp_delivery_service.send_message(message)
            return {"sent": True, "to": email, "reason": None}
        except Exception as exc:  # best effort; subscription is already committed
            logger.exception("Subscription confirmation email failed for %s", email)
            return {"sent": False, "to": email, "reason": str(exc)}


subscription_email_service = SubscriptionEmailService()
