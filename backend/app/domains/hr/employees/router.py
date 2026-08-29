from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.core.session import get_db
from app.core.business_context import business_context, request_meta
from app.domains.hr.employees.schema import (
    EmployeeCompensationUpdate,
    EmployeeCreate,
    EmployeeCreateResult,
    EmployeeListRead,
    EmployeePermissionUpdate,
    EmployeeRead,
    EmployeeResignRequest,
    EmployeeStatusRequest,
    EmployeeUpdate,
    HRConfigRead,
)
from app.domains.hr.employees.service import service


router = APIRouter(tags=["HR - Employees"])


def ctx(request: Request):
    business_id, business_user_id, role = business_context(request)
    ip_address, device_info = request_meta(request)
    return business_id, business_user_id, role, ip_address, device_info


@router.get("/config", response_model=APIResponse[HRConfigRead])
def hr_config():
    return service.config()


@router.get("/employees/me", response_model=APIResponse[EmployeeRead])
def my_employee_profile(request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, role, _, _ = ctx(request)
    if role != "EMPLOYEE":
        # OWNER/PARTNER do not have employee role_data in the current phase.
        from fastapi import HTTPException
        raise HTTPException(status_code=400, detail="Current business role is not EMPLOYEE.")
    return service.me(db, business_id=business_id, business_user_id=business_user_id)


@router.post(
    "/employees",
    response_model=APIResponse[EmployeeCreateResult],
    status_code=status.HTTP_201_CREATED,
)
def create_employee(
    payload: EmployeeCreate,
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, actor_id, _, ip, device = ctx(request)
    return service.create(
        db,
        payload=payload,
        business_id=business_id,
        actor_id=actor_id,
        ip_address=ip,
        device_info=device,
    )


@router.get("/employees", response_model=APIResponse[EmployeeListRead])
def list_employees(
    request: Request,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    status: str | None = None,
    employment_type: str | None = None,
    permission_profile: str | None = None,
    search: str | None = None,
    db: Session = Depends(get_db),
):
    business_id, _, _, _, _ = ctx(request)
    return service.list(
        db,
        business_id=business_id,
        skip=skip,
        limit=limit,
        status=status,
        employment_type=employment_type,
        permission_profile=permission_profile,
        search=search,
    )


@router.get("/employees/{business_user_id}", response_model=APIResponse[EmployeeRead])
def get_employee(
    business_user_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, _, _, _, _ = ctx(request)
    return service.get(db, business_id=business_id, business_user_id=business_user_id)


@router.patch("/employees/{business_user_id}", response_model=APIResponse[EmployeeRead])
def update_employee(
    business_user_id: int,
    payload: EmployeeUpdate,
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, actor_id, _, ip, device = ctx(request)
    return service.update(
        db,
        business_id=business_id,
        business_user_id=business_user_id,
        actor_id=actor_id,
        payload=payload,
        ip_address=ip,
        device_info=device,
    )


@router.patch("/employees/{business_user_id}/compensation", response_model=APIResponse[EmployeeRead])
def update_employee_compensation(
    business_user_id: int,
    payload: EmployeeCompensationUpdate,
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, actor_id, _, ip, device = ctx(request)
    return service.update_compensation(
        db,
        business_id=business_id,
        business_user_id=business_user_id,
        actor_id=actor_id,
        payload=payload,
        ip_address=ip,
        device_info=device,
    )


@router.patch("/employees/{business_user_id}/permissions", response_model=APIResponse[EmployeeRead])
def update_employee_permissions(
    business_user_id: int,
    payload: EmployeePermissionUpdate,
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, actor_id, _, ip, device = ctx(request)
    return service.update_permissions(
        db,
        business_id=business_id,
        business_user_id=business_user_id,
        actor_id=actor_id,
        payload=payload,
        ip_address=ip,
        device_info=device,
    )


@router.post("/employees/{business_user_id}/resign", response_model=APIResponse[EmployeeRead])
def resign_employee(
    business_user_id: int,
    payload: EmployeeResignRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, actor_id, _, ip, device = ctx(request)
    return service.resign(db,business_id=business_id,business_user_id=business_user_id,actor_id=actor_id,payload=payload,ip_address=ip,device_info=device)


@router.post("/employees/{business_user_id}/deactivate", response_model=APIResponse[EmployeeRead])
def deactivate_employee(
    business_user_id: int,
    payload: EmployeeStatusRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, actor_id, _, ip, device = ctx(request)
    return service.deactivate(db,business_id=business_id,business_user_id=business_user_id,actor_id=actor_id,payload=payload,ip_address=ip,device_info=device)


@router.post("/employees/{business_user_id}/reactivate", response_model=APIResponse[EmployeeRead])
def reactivate_employee(
    business_user_id: int,
    payload: EmployeeStatusRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, actor_id, _, ip, device = ctx(request)
    return service.reactivate(db,business_id=business_id,business_user_id=business_user_id,actor_id=actor_id,payload=payload,ip_address=ip,device_info=device)
