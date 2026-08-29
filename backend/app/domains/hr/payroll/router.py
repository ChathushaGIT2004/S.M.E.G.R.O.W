from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.core.session import get_db
from app.core.business_context import business_context, request_meta
from app.domains.hr.payroll.schema import HRPayrollGenerateRequest, PayrollCalculationRead
from app.domains.hr.payroll.service import service
from app.domains.hr.payroll.record_schema import PayrollListRead, PayrollPayRequest, PayrollRead


router = APIRouter(tags=["HR - Payroll"])


def ctx(request: Request):
    business_id, business_user_id, role = business_context(request)
    ip_address, device_info = request_meta(request)
    return business_id, business_user_id, role, ip_address, device_info


@router.post("/payroll/preview", response_model=APIResponse[PayrollCalculationRead])
def preview_payroll(payload: HRPayrollGenerateRequest, request: Request, db: Session = Depends(get_db)):
    business_id, _, _, _, _ = ctx(request)
    return service.preview(db, payload=payload, business_id=business_id)


@router.post("/payroll/generate", response_model=APIResponse[PayrollRead])
def generate_payroll(payload: HRPayrollGenerateRequest, request: Request, db: Session = Depends(get_db)):
    business_id, actor_id, _, ip, device = ctx(request)
    return service.generate(db,payload=payload,business_id=business_id,actor_id=actor_id,ip_address=ip,device_info=device)


@router.get("/payroll", response_model=APIResponse[PayrollListRead])
def list_payroll(
    request: Request,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    status: str | None = None,
    employee_id: int | None = None,
    db: Session = Depends(get_db),
):
    business_id, actor_id, role, _, _ = ctx(request)
    return service.list(db,business_id=business_id,actor_id=actor_id,role=role,skip=skip,limit=limit,status=status,employee_id=employee_id)


@router.get("/payroll/{payroll_id}", response_model=APIResponse[PayrollRead])
def get_payroll(payroll_id: int, request: Request, db: Session = Depends(get_db)):
    business_id, actor_id, role, _, _ = ctx(request)
    return service.get(db,payroll_id=payroll_id,business_id=business_id,actor_id=actor_id,role=role)


@router.post("/payroll/{payroll_id}/approve", response_model=APIResponse[PayrollRead])
def approve_payroll(payroll_id: int, request: Request, db: Session = Depends(get_db)):
    business_id, actor_id, _, ip, device = ctx(request)
    return service.approve(db,payroll_id=payroll_id,business_id=business_id,business_user_id=actor_id,ip_address=ip,device_info=device)


@router.post("/payroll/{payroll_id}/pay", response_model=APIResponse[PayrollRead])
def pay_payroll(payroll_id: int, payload: PayrollPayRequest, request: Request, db: Session = Depends(get_db)):
    business_id, actor_id, _, ip, device = ctx(request)
    return service.pay(db,payroll_id=payroll_id,payload=payload,business_id=business_id,business_user_id=actor_id,ip_address=ip,device_info=device)
