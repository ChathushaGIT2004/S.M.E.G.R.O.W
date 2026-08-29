from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.core.session import get_db
from app.domains.business.admin.schema import PublicInvitationAcceptRead, PublicInvitationRead
from app.domains.business.admin.service import service

router = APIRouter(prefix="/public/business-invitations", tags=["Public Business Invitation"])


@router.get("/{token}", response_model=APIResponse[PublicInvitationRead])
def preview(token: str, db: Session = Depends(get_db)):
    return service.public_preview(db, raw_token=token)


@router.post("/{token}/accept", response_model=APIResponse[PublicInvitationAcceptRead])
def accept(token: str, db: Session = Depends(get_db)):
    return service.public_accept(db, raw_token=token)
