from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session
from app.core.api_response import APIResponse
from app.core.session import get_db
from app.core.business_context import business_context, request_meta
from app.domains.procurement.suppliers.schema import SupplierCreate, SupplierListRead, SupplierRead, SupplierUpdate
from app.domains.procurement.suppliers.service import service

router = APIRouter(prefix="/suppliers", tags=["Suppliers"])

@router.post("", response_model=APIResponse[SupplierRead])
def create_supplier(payload: SupplierCreate, request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, _ = business_context(request); ip, device = request_meta(request)
    return service.create(db, payload=payload, business_id=business_id, business_user_id=business_user_id, ip_address=ip, device_info=device)

@router.get("", response_model=APIResponse[SupplierListRead])
def list_suppliers(request: Request, skip: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=500), search: str | None = None, category: str | None = None, status: str | None = None, db: Session = Depends(get_db)):
    business_id, _, _ = business_context(request)
    return service.list(db, business_id=business_id, skip=skip, limit=limit, search=search, category=category, status=status)

@router.get("/{supplier_id}", response_model=APIResponse[SupplierRead])
def get_supplier(supplier_id: int, request: Request, db: Session = Depends(get_db)):
    business_id, _, _ = business_context(request)
    return service.get(db, supplier_id=supplier_id, business_id=business_id)

@router.patch("/{supplier_id}", response_model=APIResponse[SupplierRead])
def update_supplier(supplier_id: int, payload: SupplierUpdate, request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, _ = business_context(request); ip, device = request_meta(request)
    return service.update(db, supplier_id=supplier_id, payload=payload, business_id=business_id, business_user_id=business_user_id, ip_address=ip, device_info=device)

@router.delete("/{supplier_id}", response_model=APIResponse[None])
def delete_supplier(supplier_id: int, request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, _ = business_context(request); ip, device = request_meta(request)
    return service.delete(db, supplier_id=supplier_id, business_id=business_id, business_user_id=business_user_id, ip_address=ip, device_info=device)
