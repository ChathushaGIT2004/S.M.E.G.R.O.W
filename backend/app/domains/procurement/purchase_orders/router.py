from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.core.session import get_db
from app.core.business_context import business_context, request_meta
from app.domains.procurement.purchase_orders.schema import (
    PurchaseOrderCreate,
    PurchaseOrderListRead,
    PurchaseOrderRead,
    PurchaseOrderReceive,
    PurchaseOrderUpdate,
)
from app.domains.procurement.purchase_orders.service import service

router = APIRouter(prefix="/purchase-orders", tags=["Supplier Purchase Orders"])


def context(request: Request):
    business_id, business_user_id, _ = business_context(request)
    ip, device = request_meta(request)
    return business_id, business_user_id, ip, device


@router.post("", response_model=APIResponse[PurchaseOrderRead])
def create_purchase_order(payload: PurchaseOrderCreate, request: Request, db: Session = Depends(get_db)):
    b, u, ip, device = context(request)
    return service.create(db, payload=payload, business_id=b, business_user_id=u, ip_address=ip, device_info=device)


@router.get("", response_model=APIResponse[PurchaseOrderListRead])
def list_purchase_orders(request: Request, skip: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=500), supplier_id: int | None = None, status: str | None = None, db: Session = Depends(get_db)):
    b, _, _, _ = context(request)
    return service.list(db, business_id=b, skip=skip, limit=limit, supplier_id=supplier_id, status=status)


@router.get("/{purchase_order_id}", response_model=APIResponse[PurchaseOrderRead])
def get_purchase_order(purchase_order_id: int, request: Request, db: Session = Depends(get_db)):
    b, _, _, _ = context(request)
    return service.get(db, purchase_order_id=purchase_order_id, business_id=b)


@router.patch("/{purchase_order_id}", response_model=APIResponse[PurchaseOrderRead])
def update_purchase_order(purchase_order_id: int, payload: PurchaseOrderUpdate, request: Request, db: Session = Depends(get_db)):
    b, u, ip, device = context(request)
    return service.update(db, purchase_order_id=purchase_order_id, payload=payload, business_id=b, business_user_id=u, ip_address=ip, device_info=device)


@router.post("/{purchase_order_id}/receive", response_model=APIResponse[PurchaseOrderRead])
def receive_purchase_order(purchase_order_id: int, payload: PurchaseOrderReceive, request: Request, db: Session = Depends(get_db)):
    b, u, ip, device = context(request)
    return service.receive(db, purchase_order_id=purchase_order_id, payload=payload, business_id=b, business_user_id=u, ip_address=ip, device_info=device)
