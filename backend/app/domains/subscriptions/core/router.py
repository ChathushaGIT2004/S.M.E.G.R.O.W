from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.core.business_context import business_context, request_meta
from app.core.session import get_db
from app.domains.subscriptions.core.schema import (
    CheckoutPaymentConfirm,
    CheckoutRead,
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
from app.domains.subscriptions.core.service import service

router = APIRouter(prefix="/subscriptions", tags=["Subscriptions"])


def c(request: Request):
    business_id, business_user_id, _ = business_context(request)
    ip_address, device_info = request_meta(request)
    return business_id, business_user_id, ip_address, device_info


@router.get("/checkout-capabilities")
def checkout_capabilities():
    """Small compatibility probe for the React checkout flow."""
    return {
        "success": True,
        "message": "Subscription checkout API is ready.",
        "data": {
            "checkout_version": "4.2",
            "complete_endpoint": "/api/subscriptions/checkout/{checkout_id}/complete",
            "cancel_endpoint": "/api/subscriptions/checkout/{checkout_id}/cancel",
        },
        "error": None,
    }


@router.get("/current", response_model=APIResponse[SubscriptionOverview])
def current_subscription(request: Request, db: Session = Depends(get_db)):
    business_id, _, _, _ = c(request)
    return service.current(db, business_id=business_id)


@router.get("", response_model=APIResponse[list[SubscriptionRead]])
def subscription_history(request: Request, db: Session = Depends(get_db)):
    business_id, _, _, _ = c(request)
    return service.history(db, business_id=business_id)


@router.get("/payments", response_model=APIResponse[list[PaymentRead]])
def payment_history(request: Request, db: Session = Depends(get_db)):
    business_id, _, _, _ = c(request)
    return service.payments(db, business_id=business_id)


@router.get("/payments/{transaction_id}/receipt", response_model=APIResponse[ReceiptRead])
def payment_receipt(transaction_id: int, request: Request, db: Session = Depends(get_db)):
    business_id, _, _, _ = c(request)
    return service.receipt(db, transaction_id=transaction_id, business_id=business_id)


@router.post("", response_model=APIResponse)
def activate_free_subscription(payload: SubscriptionCreate, request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, ip_address, device_info = c(request)
    return service.create(db, payload=payload, business_id=business_id, business_user_id=business_user_id, ip_address=ip_address, device_info=device_info)


@router.post("/checkout", response_model=APIResponse[CheckoutRead])
def create_checkout(payload: SubscriptionCheckoutCreate, request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, ip_address, device_info = c(request)
    return service.checkout(db, payload=payload, business_id=business_id, business_user_id=business_user_id, ip_address=ip_address, device_info=device_info)


@router.post("/{subscription_id}/change-plan/checkout", response_model=APIResponse[CheckoutRead])
def change_plan_checkout(subscription_id: int, payload: SubscriptionChangeCheckoutCreate, request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, ip_address, device_info = c(request)
    return service.change_checkout(db, subscription_id=subscription_id, payload=payload, business_id=business_id, business_user_id=business_user_id, ip_address=ip_address, device_info=device_info)


@router.post("/{subscription_id}/change-plan/free", response_model=APIResponse)
def change_plan_to_free(subscription_id: int, payload: SubscriptionChangeCheckoutCreate, request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, ip_address, device_info = c(request)
    return service.change_free(db, subscription_id=subscription_id, payload=payload, business_id=business_id, business_user_id=business_user_id, ip_address=ip_address, device_info=device_info)


@router.post("/{subscription_id}/renew/checkout", response_model=APIResponse[CheckoutRead])
def renew_checkout(subscription_id: int, payload: SubscriptionRenewCheckoutCreate, request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, ip_address, device_info = c(request)
    return service.renew_checkout(db, subscription_id=subscription_id, payload=payload, business_id=business_id, business_user_id=business_user_id, ip_address=ip_address, device_info=device_info)


@router.get("/checkout/{checkout_id}", response_model=APIResponse[CheckoutRead])
def checkout_status(checkout_id: str, request: Request, db: Session = Depends(get_db)):
    business_id, _, _, _ = c(request)
    return service.checkout_status(db, checkout_id=checkout_id, business_id=business_id)


@router.post("/checkout/{checkout_id}/complete", response_model=APIResponse)
def complete_checkout(checkout_id: str, payload: CheckoutPaymentConfirm, request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, ip_address, device_info = c(request)
    return service.complete_checkout(
        db, checkout_id=checkout_id, payload=payload, business_id=business_id,
        business_user_id=business_user_id, ip_address=ip_address, device_info=device_info,
    )


@router.post("/checkout/{checkout_id}/cancel", response_model=APIResponse[CheckoutRead])
def cancel_checkout(checkout_id: str, request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, ip_address, device_info = c(request)
    return service.cancel_checkout(
        db, checkout_id=checkout_id, business_id=business_id, business_user_id=business_user_id,
        ip_address=ip_address, device_info=device_info,
    )


@router.post("/{subscription_id}/cancel", response_model=APIResponse[SubscriptionRead])
def cancel_subscription(subscription_id: int, payload: SubscriptionCancel, request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, ip_address, device_info = c(request)
    return service.cancel(db, subscription_id=subscription_id, payload=payload, business_id=business_id, business_user_id=business_user_id, ip_address=ip_address, device_info=device_info)


@router.post("/{subscription_id}/resume", response_model=APIResponse[SubscriptionRead])
def resume_subscription(subscription_id: int, request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, ip_address, device_info = c(request)
    return service.resume(db, subscription_id=subscription_id, business_id=business_id, business_user_id=business_user_id, ip_address=ip_address, device_info=device_info)
