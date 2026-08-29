from datetime import date
from pathlib import Path
from types import SimpleNamespace

from app.domains.subscriptions.core.service import service
from app.security.permission_resolver import permission_resolver

ROOT = Path(__file__).resolve().parents[2]


def test_billing_cycle_date_math_handles_month_and_year():
    assert service._add_cycle(date(2026, 1, 31), "MONTHLY") == date(2026, 2, 28)
    assert service._add_cycle(date(2026, 2, 28), "ANNUAL") == date(2027, 2, 28)


def test_plan_pricing_is_server_side_and_cycle_aware():
    plan = SimpleNamespace(plan_name="PREMIUM", planpricing={"currency": "LKR", "monthly_lkr": 5000, "annual_lkr": 50000})
    monthly, currency = service._pricing(plan, "MONTHLY")
    annual, _ = service._pricing(plan, "ANNUAL")
    assert float(monthly) == 5000
    assert float(annual) == 50000
    assert currency == "LKR"


def test_free_plan_can_have_zero_price():
    plan = SimpleNamespace(plan_name="FREE", planpricing={"currency": "LKR"})
    amount, _ = service._pricing(plan, "MONTHLY")
    assert float(amount) == 0


def test_subscription_write_routes_remain_owner_level_permissions():
    assert permission_resolver.resolve("subscriptions", "POST", "/api/subscriptions/10/change-plan/checkout") == "SUBSCRIPTIONS_UPDATE"
    assert permission_resolver.resolve("subscriptions", "POST", "/api/subscriptions/10/change-plan/free") == "SUBSCRIPTIONS_UPDATE"
    assert permission_resolver.resolve("subscriptions", "POST", "/api/subscriptions/checkout/SGW-1/complete") == "SUBSCRIPTIONS_UPDATE"
    assert permission_resolver.resolve("subscriptions", "POST", "/api/subscriptions/10/cancel") == "SUBSCRIPTIONS_CANCEL"


def test_checkout_reuses_existing_financial_transaction_table():
    model = (ROOT / "backend/app/models/subscription.py").read_text()
    transaction = (ROOT / "backend/app/models/financial_transaction.py").read_text()
    assert '__tablename__ = "subscriptions"' in model
    assert '__tablename__ = "financial_transactions"' in transaction
    assert "subscription_payments" not in model.lower()


def test_frontend_uses_internal_secure_checkout_without_external_provider():
    js = (ROOT / "frontend 2/public/legacy/js/subscription.js").read_text()
    assert "SMEGROW Secure Checkout" in js
    assert "/complete" in js
    assert "https://www.payhere.lk" not in js
    assert "Simulate successful payment" not in js
    assert "Simulate declined payment" not in js
    assert "You're subscribed to" in js
    assert "END_OF_PERIOD" in js


def test_paid_plan_direct_activation_is_blocked_in_service():
    source = (ROOT / "backend/app/domains/subscriptions/core/service.py").read_text()
    assert "Paid plans must be activated through subscription checkout." in source
    assert "def complete_checkout" in source
    assert "card_last4" in source
    assert "SMEGROW_SECUREPAY" in source


def test_subscription_confirmation_email_is_implemented():
    source = (ROOT / "backend/app/domains/subscriptions/core/email_service.py").read_text()
    assert "You're subscribed to SMEGROW" in source
    assert "smtp_delivery_service.send_message" in source
    assert "Business Administration → Subscription" in source
