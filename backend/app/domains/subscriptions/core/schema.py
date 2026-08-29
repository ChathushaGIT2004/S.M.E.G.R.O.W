from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

BillingCycle = Literal["MONTHLY", "ANNUAL"]
CancelMode = Literal["IMMEDIATE", "END_OF_PERIOD"]


class SubscriptionCreate(BaseModel):
    """Compatibility request for zero-cost plans only."""

    plan_id: int
    start_date: date = Field(default_factory=date.today)
    billing_cycle: BillingCycle = "MONTHLY"


class SubscriptionCheckoutCreate(BaseModel):
    plan_id: int
    billing_cycle: BillingCycle = "MONTHLY"


class SubscriptionChangeCheckoutCreate(BaseModel):
    plan_id: int
    billing_cycle: BillingCycle = "MONTHLY"


class SubscriptionRenewCheckoutCreate(BaseModel):
    billing_cycle: BillingCycle | None = None


class CheckoutPaymentConfirm(BaseModel):
    """Confirmation payload from SMEGROW's internal checkout UI.

    The browser never sends the full card number or CVV to the backend. Only
    display-safe metadata is recorded with the subscription transaction.
    """

    cardholder_name: str = Field(min_length=2, max_length=120)
    payment_brand: str = Field(default="CARD", max_length=30)
    card_last4: str = Field(min_length=4, max_length=4)

    @field_validator("card_last4")
    @classmethod
    def last4_digits_only(cls, value: str) -> str:
        value = str(value).strip()
        if not value.isdigit() or len(value) != 4:
            raise ValueError("card_last4 must contain exactly four digits")
        return value


class SubscriptionCancel(BaseModel):
    mode: CancelMode = "IMMEDIATE"
    reason: str | None = Field(default=None, max_length=500)


class SubscriptionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    subscription_id: int
    business_id: int
    plan_id: int
    start_date: date
    end_date: date | None = None
    status: str
    billing_cycle: str = "MONTHLY"
    next_billing_date: date | None = None
    auto_renew: bool = True
    cancel_at_period_end: bool = False
    payment_status: str = "PAID"
    last_payment_transaction_id: int | None = None
    gateway_provider: str | None = None
    gateway_subscription_id: str | None = None
    gateway_status: str | None = None
    created_at: datetime
    updated_at: datetime
    created_by: int | None = None
    updated_by: int | None = None


class SubscriptionOverview(BaseModel):
    subscription: SubscriptionRead | None = None
    plan: dict[str, Any] | None = None
    cancellation_note: str | None = None


class CheckoutRead(BaseModel):
    checkout_id: str
    transaction_id: int
    action: str
    status: str
    business_id: int
    target_plan_id: int
    target_plan_name: str
    billing_cycle: str
    amount: float
    currency: str
    current_subscription_id: int | None = None
    created_at: datetime
    gateway_state: str
    provider: str = "SMEGROW_SECUREPAY"


class PaymentRead(BaseModel):
    transaction_id: int
    transaction_date: date
    amount: float
    method: str
    status: str
    reference_id: int | None = None
    checkout_id: str | None = None
    action: str | None = None
    plan_id: int | None = None
    plan_name: str | None = None
    billing_cycle: str | None = None
    currency: str = "LKR"
    gateway_state: str | None = None
    receipt_number: str | None = None
    failure_code: str | None = None
    failure_message: str | None = None
    gateway_payment_id: str | None = None
    created_at: datetime


class ReceiptRead(BaseModel):
    receipt_number: str
    transaction_id: int
    paid_at: str | None = None
    business_id: int
    subscription_id: int | None = None
    plan_name: str
    billing_cycle: str
    amount: float
    currency: str
    payment_method: str
    gateway: str
    gateway_payment_id: str | None = None
