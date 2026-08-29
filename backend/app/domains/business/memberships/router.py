from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.core.api_response import APIResponse, success_response
from app.core.session import get_db
from app.domains.business.memberships.schema import BusinessUserCreate, BusinessUserRead, BusinessUserUpdate
from app.domains.business.memberships.service import service
from app.core.business_context import business_context


router = APIRouter(prefix="/business-users", tags=["BusinessUser"])


def active_business(request: Request) -> int:
    business_id, _, _ = business_context(request)
    return business_id


@router.post("", response_model=APIResponse[BusinessUserRead], status_code=status.HTTP_409_CONFLICT)
def create_business_users(payload: BusinessUserCreate, request: Request, db: Session = Depends(get_db)):
    raise HTTPException(status_code=409, detail="Use /api/business-admin/invitations to add owners, partners or employees.")


@router.get("/{entity_id}", response_model=APIResponse[BusinessUserRead])
def get_business_users(entity_id: int, request: Request, db: Session = Depends(get_db)):
    try:
        entity = service.get(db, entity_id, business_id=active_business(request))
        return success_response("BusinessUser retrieved successfully", BusinessUserRead.model_validate(entity))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("", response_model=APIResponse[list[BusinessUserRead]])
def list_business_users(request: Request, offset: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=500), db: Session = Depends(get_db)):
    entities = service.list(db, business_id=active_business(request), offset=offset, limit=limit)
    return success_response("BusinessUser list retrieved successfully", [BusinessUserRead.model_validate(item) for item in entities])


@router.patch("/{entity_id}", response_model=APIResponse[BusinessUserRead])
def update_business_users(entity_id: int, payload: BusinessUserUpdate, request: Request, db: Session = Depends(get_db)):
    raise HTTPException(status_code=409, detail="Use /api/business-admin/members/{id} and its permission/status actions to manage memberships.")


@router.delete("/{entity_id}", response_model=APIResponse[None])
def delete_business_users(entity_id: int, request: Request, db: Session = Depends(get_db)):
    raise HTTPException(status_code=409, detail="Memberships are retained for audit history. Use /api/business-admin/members/{id}/remove instead.")

