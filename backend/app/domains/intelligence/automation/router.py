from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.core.session import get_db
from app.domains.intelligence.automation.schema import (
    AILatestDomainRead,
    AIModelRunRead,
    AIRefreshRead,
    AISchedulerStatusRead,
)
from app.domains.intelligence.automation.service import service
from app.core.business_context import business_context


router = APIRouter(
    prefix="/ai-insights/automation",
    tags=["AI Automation"],
)


def context(request: Request):
    business_id, business_user_id, _ = business_context(request)
    return business_id, business_user_id


@router.get("/status", response_model=APIResponse[AISchedulerStatusRead])
def status(
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, _ = context(request)
    return APIResponse(
        success=True,
        message="AI automation status loaded successfully.",
        data=service.scheduler_status(db, business_id=business_id),
        error=None,
    )


@router.get("/latest/{domain}", response_model=APIResponse[AILatestDomainRead])
def latest(
    domain: str,
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, _ = context(request)
    return APIResponse(
        success=True,
        message="Latest saved AI results loaded successfully.",
        data=service.latest_domain(db, business_id=business_id, domain=domain),
        error=None,
    )


@router.get("/runs", response_model=APIResponse[list[AIModelRunRead]])
def runs(
    request: Request,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    business_id, _ = context(request)
    return APIResponse(
        success=True,
        message="AI model run history loaded successfully.",
        data=service.list_runs(db, business_id=business_id, skip=skip, limit=limit),
        error=None,
    )


@router.post("/refresh/{domain}", response_model=APIResponse[AIRefreshRead])
def refresh(
    domain: str,
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, business_user_id = context(request)
    return APIResponse(
        success=True,
        message="Premium AI refresh processed.",
        data=service.refresh_domain(
            db,
            business_id=business_id,
            business_user_id=business_user_id,
            domain=domain,
        ),
        error=None,
    )
