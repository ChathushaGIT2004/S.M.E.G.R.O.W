from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.core.session import get_db
from app.core.business_context import business_context, request_meta
from app.domains.hr.workforce.schema import (
    HRWorkforcePlanRead,
    HRWorkforcePlanRequest,
    HRWorkforcePlanSavedRead,
)
from app.domains.hr.workforce.service import service


router = APIRouter(tags=["HR - Workforce Intelligence"])


def ctx(request: Request):
    business_id, business_user_id, role = business_context(request)
    ip_address, device_info = request_meta(request)
    return business_id, business_user_id, role, ip_address, device_info


@router.post("/workforce/preview", response_model=APIResponse[HRWorkforcePlanRead])
def workforce_preview(payload: HRWorkforcePlanRequest, request: Request, db: Session = Depends(get_db)):
    business_id, _, _, _, _ = ctx(request)
    return service.dashboard(db, business_id=business_id, payload=payload)


@router.post("/workforce/plan", response_model=APIResponse[HRWorkforcePlanSavedRead])
def generate_workforce_plan(payload: HRWorkforcePlanRequest, request: Request, db: Session = Depends(get_db)):
    business_id, actor_id, _, ip, device = ctx(request)
    return service.generate_plan(db,business_id=business_id,business_user_id=actor_id,payload=payload,ip_address=ip,device_info=device)


@router.get("/workforce/plan/latest", response_model=APIResponse[HRWorkforcePlanSavedRead])
def latest_workforce_plan(request: Request, db: Session = Depends(get_db)):
    business_id, _, _, _, _ = ctx(request)
    return service.latest_plan(db, business_id=business_id)
