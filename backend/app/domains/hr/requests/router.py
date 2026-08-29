from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.core.session import get_db
from app.core.business_context import business_context, request_meta
from app.domains.hr.requests.record_schema import (
    EmployeeRequestListRead,
    EmployeeRequestRead,
    EmployeeRequestReview,
)
from app.domains.hr.requests.schema import HRRequestCreate, HRRequestUpdate
from app.domains.hr.requests.service import service


router = APIRouter(tags=["HR - Requests"])


def ctx(request: Request):
    business_id, business_user_id, role = business_context(request)
    ip_address, device_info = request_meta(request)
    return business_id, business_user_id, role, ip_address, device_info


@router.post("/requests", response_model=APIResponse[EmployeeRequestRead])
def create_request(payload: HRRequestCreate, request: Request, db: Session = Depends(get_db)):
    business_id, actor_id, _, ip, device = ctx(request)
    return service.create(db,payload=payload,business_id=business_id,business_user_id=actor_id,ip_address=ip,device_info=device)


@router.get("/requests", response_model=APIResponse[EmployeeRequestListRead])
def list_requests(
    request: Request,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    status: str | None = None,
    requested_by: int | None = None,
    request_type: str | None = None,
    db: Session = Depends(get_db),
):
    business_id, actor_id, role, _, _ = ctx(request)
    return service.list(db,business_id=business_id,actor_id=actor_id,role=role,skip=skip,limit=limit,status=status,requested_by=requested_by,request_type=request_type)


@router.get("/requests/{request_id}", response_model=APIResponse[EmployeeRequestRead])
def get_request(request_id: int, request: Request, db: Session = Depends(get_db)):
    business_id, actor_id, role, _, _ = ctx(request)
    return service.get(db,request_id=request_id,business_id=business_id,actor_id=actor_id,role=role)


@router.patch("/requests/{request_id}", response_model=APIResponse[EmployeeRequestRead])
def update_request(request_id: int, payload: HRRequestUpdate, request: Request, db: Session = Depends(get_db)):
    business_id, actor_id, role, ip, device = ctx(request)
    return service.update(db,request_id=request_id,payload=payload,business_id=business_id,business_user_id=actor_id,role=role,ip_address=ip,device_info=device)


@router.post("/requests/{request_id}/approve", response_model=APIResponse[EmployeeRequestRead])
def approve_request(request_id: int, payload: EmployeeRequestReview, request: Request, db: Session = Depends(get_db)):
    business_id, actor_id, role, ip, device = ctx(request)
    return service.approve(db,request_id=request_id,payload=payload,business_id=business_id,business_user_id=actor_id,role=role,ip_address=ip,device_info=device)


@router.post("/requests/{request_id}/reject", response_model=APIResponse[EmployeeRequestRead])
def reject_request(request_id: int, payload: EmployeeRequestReview, request: Request, db: Session = Depends(get_db)):
    business_id, actor_id, role, ip, device = ctx(request)
    return service.reject(db,request_id=request_id,payload=payload,business_id=business_id,business_user_id=actor_id,role=role,ip_address=ip,device_info=device)


@router.delete("/requests/{request_id}", response_model=APIResponse[None])
def withdraw_request(request_id: int, request: Request, db: Session = Depends(get_db)):
    business_id, actor_id, role, ip, device = ctx(request)
    return service.withdraw(db,request_id=request_id,business_id=business_id,business_user_id=actor_id,role=role,ip_address=ip,device_info=device)
