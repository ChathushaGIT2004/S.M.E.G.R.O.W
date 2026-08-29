from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.core.session import get_db
from app.domains.reporting.backups.service import service
from app.core.business_context import business_context

router = APIRouter(prefix="/backups", tags=["Backup & Restore"])


@router.post("", response_model=APIResponse[dict])
def create_backup(request: Request, db: Session = Depends(get_db)):
    b, _, _ = business_context(request)
    return APIResponse(success=True, message="Business backup created.", data=service.create(db, business_id=b), error=None)


@router.get("", response_model=APIResponse[list[dict]])
def list_backups(request: Request):
    b, _, _ = business_context(request)
    return APIResponse(success=True, message="Business backups retrieved.", data=service.list(business_id=b), error=None)


@router.get("/{filename}")
def download_backup(filename: str, request: Request):
    b, _, _ = business_context(request)
    path = service.path(business_id=b, filename=filename)
    return FileResponse(path, media_type="application/zip", filename=path.name)


@router.post("/{filename}/restore", response_model=APIResponse[dict])
def restore_backup(filename: str, request: Request, confirm: bool = False, db: Session = Depends(get_db)):
    b, _, _ = business_context(request)
    return APIResponse(success=True, message="Business backup restored.", data=service.restore(db, business_id=b, filename=filename, confirm=confirm), error=None)
