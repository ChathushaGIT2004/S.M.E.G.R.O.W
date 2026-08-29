from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session
from app.core.api_response import APIResponse
from app.core.session import get_db
from app.core.business_context import business_context, request_meta
from app.domains.crm.customers.schema import CustomerCreate, CustomerListRead, CustomerRead, CustomerUpdate
from app.domains.crm.customers.service import service

router = APIRouter(prefix="/customers", tags=["Customers"])

@router.post("", response_model=APIResponse[CustomerRead])
def create_customer(payload: CustomerCreate, request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, _ = business_context(request); ip, device = request_meta(request)
    return service.create(db, payload=payload, business_id=business_id, business_user_id=business_user_id, ip_address=ip, device_info=device)

@router.get("", response_model=APIResponse[CustomerListRead])
def list_customers(request: Request, skip: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=500), search: str | None = None, status: str | None = None, db: Session = Depends(get_db)):
    business_id, _, _ = business_context(request)
    return service.list(db, business_id=business_id, skip=skip, limit=limit, search=search, status=status)



# ============================================================
# CRM / CUSTOMER INTELLIGENCE
# Uses existing Customer, SalesDocument, SalesDocumentLine and Feedback data.
# No new database tables.
# ============================================================

@router.get("/crm/overview", response_model=APIResponse)
def customer_crm_overview(
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, _, _ = business_context(request)
    return service.crm_overview(
        db,
        business_id=business_id,
    )


@router.get("/crm/profiles", response_model=APIResponse)
def customer_crm_profiles(
    request: Request,
    segment: str | None = None,
    sort_by: str = Query("crm_score"),
    descending: bool = True,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    business_id, _, _ = business_context(request)
    return service.crm_profiles(
        db,
        business_id=business_id,
        segment=segment,
        sort_by=sort_by,
        descending=descending,
        skip=skip,
        limit=limit,
    )


@router.get("/crm/top", response_model=APIResponse)
def top_customers(
    request: Request,
    limit: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    business_id, _, _ = business_context(request)
    return service.crm_profiles(
        db,
        business_id=business_id,
        sort_by="total_spent",
        limit=limit,
    )


@router.get("/crm/segments/{segment}", response_model=APIResponse)
def customer_segment(
    segment: str,
    request: Request,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    business_id, _, _ = business_context(request)
    return service.crm_profiles(
        db,
        business_id=business_id,
        segment=segment,
        skip=skip,
        limit=limit,
    )


@router.get("/{customer_id}/crm", response_model=APIResponse)
def customer_crm_profile(
    customer_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, _, _ = business_context(request)
    return service.crm_profile(
        db,
        business_id=business_id,
        customer_id=customer_id,
    )


@router.get("/{customer_id}/purchases", response_model=APIResponse)
def customer_purchase_history(
    customer_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, _, _ = business_context(request)
    return service.purchase_history(
        db,
        business_id=business_id,
        customer_id=customer_id,
    )


@router.get("/{customer_id}/feedback-history", response_model=APIResponse)
def customer_feedback_history(
    customer_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, _, _ = business_context(request)
    return service.feedback_history(
        db,
        business_id=business_id,
        customer_id=customer_id,
    )


@router.get("/{customer_id}", response_model=APIResponse[CustomerRead])
def get_customer(customer_id: int, request: Request, db: Session = Depends(get_db)):
    business_id, _, _ = business_context(request)
    return service.get(db, customer_id=customer_id, business_id=business_id)

@router.patch("/{customer_id}", response_model=APIResponse[CustomerRead])
def update_customer(customer_id: int, payload: CustomerUpdate, request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, _ = business_context(request); ip, device = request_meta(request)
    return service.update(db, customer_id=customer_id, payload=payload, business_id=business_id, business_user_id=business_user_id, ip_address=ip, device_info=device)

@router.delete("/{customer_id}", response_model=APIResponse[None])
def delete_customer(customer_id: int, request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, _ = business_context(request); ip, device = request_meta(request)
    return service.delete(db, customer_id=customer_id, business_id=business_id, business_user_id=business_user_id, ip_address=ip, device_info=device)
