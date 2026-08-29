from fastapi import APIRouter, Depends, Query, Request, HTTPException
from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.core.session import get_db
from app.domains.intelligence.explanation.schema import AIExplanationRead
from app.domains.intelligence.explanation.service import service
from app.core.business_context import business_context


# Deliberately mounted beneath /analytics so existing ANALYTICS_READ RBAC applies.
# All endpoints are GET-only and the service performs SELECT-only database access.
router = APIRouter(prefix="/analytics/explain", tags=["AI Explanation"])


@router.get("/status", response_model=APIResponse[dict])
def status(request: Request):
    business_context(request)
    return APIResponse(
        success=True,
        message="SMEGROW AI explanation status retrieved.",
        data=service.status(),
        error=None,
    )


@router.get("/{domain}", response_model=APIResponse[AIExplanationRead])
def explain_domain(
    domain: str,
    request: Request,
    language: str = Query("en", pattern="^(en|si|ta)$"),
    db: Session = Depends(get_db),
):
    business_id, _, _ = business_context(request)
    try:
        result = service.explain(
            db,
            business_id=business_id,
            domain=domain,
            language=language,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return APIResponse(
        success=True,
        message=f"{domain.title()} explanation generated from read-only analytics and ML results.",
        data=result,
        error=None,
    )
