from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.core.session import get_db
from app.core.business_context import business_context
from app.domains.hr.dashboard.schema import HRDashboardRead
from app.domains.hr.dashboard.service import service


router = APIRouter(tags=["HR - Dashboard"])


@router.get("/dashboard", response_model=APIResponse[HRDashboardRead])
def hr_dashboard(
    request: Request,
    include_workforce: bool = Query(True),
    db: Session = Depends(get_db),
):
    business_id, _, _ = business_context(request)
    return service.dashboard(db, business_id=business_id, include_workforce=include_workforce)
