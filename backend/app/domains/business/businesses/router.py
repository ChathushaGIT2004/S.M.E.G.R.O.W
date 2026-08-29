from fastapi import APIRouter, Depends, File, Request, UploadFile
from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.core.session import get_db
from app.domains.business.businesses.schema import BusinessCreate, BusinessCreateResult, BusinessListRead, BusinessRead, BusinessUpdate, BusinessOpeningFinancialSetup, BusinessOpeningFinancialResult
from app.domains.business.businesses.service import service
from app.core.business_context import business_context, request_meta
from app.core.media_storage import save_image_upload


router = APIRouter(prefix="/business", tags=["Business"])


@router.post("", response_model=APIResponse[BusinessCreateResult])
def create_business(payload: BusinessCreate, request: Request, db: Session = Depends(get_db)):
    external_session = request.state.session
    ip_address, device_info = request_meta(request)
    return service.create(
        db=db,
        payload=payload,
        auth_session_id=external_session.session_id,
        ip_address=ip_address,
        device_info=device_info,
    )


@router.post("/opening-financial-position", response_model=APIResponse[BusinessOpeningFinancialResult])
def setup_opening_financial_position(
    payload: BusinessOpeningFinancialSetup,
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, business_user_id, role = business_context(request)
    ip_address, device_info = request_meta(request)
    return service.setup_opening_financial_position(
        db, payload=payload, business_id=business_id,
        business_user_id=business_user_id, role=role,
        ip_address=ip_address, device_info=device_info,
    )


@router.get("/current", response_model=APIResponse[BusinessRead])
def current_business(request: Request, db: Session = Depends(get_db)):
    business_id, _, _ = business_context(request)
    return service.get_current(db, business_id=business_id)


@router.get("", response_model=APIResponse[BusinessListRead])
def list_my_businesses(request: Request, db: Session = Depends(get_db)):
    session = request.state.session
    return service.list_for_user(db, user_id=session.user_id)


@router.patch("/current", response_model=APIResponse[BusinessRead])
def update_business(payload: BusinessUpdate, request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, _ = business_context(request)
    return service.update_current(db, business_id=business_id, business_user_id=business_user_id, payload=payload)


@router.delete("/current", response_model=APIResponse[BusinessRead])
def deactivate_business(request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, _ = business_context(request)
    return service.deactivate_current(db, business_id=business_id, business_user_id=business_user_id)


@router.post("/current/logo", response_model=APIResponse[BusinessRead])
async def upload_business_logo(
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    business_id, business_user_id, _ = business_context(request)
    url = await save_image_upload(
        file,
        relative_dir=f"businesses/{business_id}/branding",
        stem="logo",
    )
    return service.set_logo(
        db, business_id=business_id, business_user_id=business_user_id, logo_url=url
    )


@router.delete("/current/logo", response_model=APIResponse[BusinessRead])
def remove_business_logo(request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, _ = business_context(request)
    return service.remove_logo(
        db, business_id=business_id, business_user_id=business_user_id
    )
