from fastapi import APIRouter, Depends, File, Request, UploadFile
from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.core.media_storage import save_image_upload
from app.core.session import get_db
from app.core.business_context import business_context, request_meta
from app.domains.hr.requests.record_schema import EmployeeRequestCreate, EmployeeRequestRead
from app.domains.identity.account.schema import (
    MyAccessRead,
    MyAccountSummaryRead,
    MyMessageRead,
    MyOnboardingRead,
    MyPaymentsRead,
    MyProfileRead,
    MyProfileUpdate,
    MyRequestRead,
)
from app.domains.identity.account.service import service

router = APIRouter(prefix="/my-account", tags=["My Account"])


def ctx(request: Request):
    business_id, business_user_id, _ = business_context(request)
    session = request.state.session
    ip, device = request_meta(request)
    return business_id, business_user_id, int(session.user_id), ip, device


@router.get("/summary", response_model=APIResponse[MyAccountSummaryRead])
def summary(request: Request, db: Session = Depends(get_db)):
    b, bu, u, _, _ = ctx(request)
    return service.summary(db, business_id=b, business_user_id=bu, user_id=u)


@router.get("/profile", response_model=APIResponse[MyProfileRead])
def profile(request: Request, db: Session = Depends(get_db)):
    b, bu, u, _, _ = ctx(request)
    return service.profile(db, business_id=b, business_user_id=bu, user_id=u)


@router.patch("/profile", response_model=APIResponse[MyProfileRead])
def update_profile(payload: MyProfileUpdate, request: Request, db: Session = Depends(get_db)):
    b, bu, u, _, _ = ctx(request)
    return service.update_profile(db, business_id=b, business_user_id=bu, user_id=u, payload=payload)


@router.post("/profile/image", response_model=APIResponse[MyProfileRead])
async def upload_profile_image(request: Request, file: UploadFile = File(...), db: Session = Depends(get_db)):
    b, bu, u, _, _ = ctx(request)
    url = await save_image_upload(file, relative_dir=f"users/{u}/profile", stem="profile")
    return service.set_profile_image(db, business_id=b, business_user_id=bu, user_id=u, image_url=url)


@router.delete("/profile/image", response_model=APIResponse[MyProfileRead])
def remove_profile_image(request: Request, db: Session = Depends(get_db)):
    b, bu, u, _, _ = ctx(request)
    return service.remove_profile_image(db, business_id=b, business_user_id=bu, user_id=u)


@router.get("/onboarding", response_model=APIResponse[MyOnboardingRead])
def onboarding_status(request: Request, db: Session = Depends(get_db)):
    b, bu, u, _, _ = ctx(request)
    return service.onboarding_status(db, business_id=b, business_user_id=bu, user_id=u)


@router.post("/onboarding/complete", response_model=APIResponse[MyOnboardingRead])
def complete_onboarding(request: Request, db: Session = Depends(get_db)):
    b, bu, u, _, _ = ctx(request)
    return service.complete_onboarding(db, business_id=b, business_user_id=bu, user_id=u)


@router.get("/access", response_model=APIResponse[MyAccessRead])
def access(request: Request, db: Session = Depends(get_db)):
    b, bu, u, _, _ = ctx(request)
    return service.access(db, business_id=b, business_user_id=bu, user_id=u)


@router.get("/payments", response_model=APIResponse[MyPaymentsRead])
def payments(request: Request, db: Session = Depends(get_db)):
    b, bu, u, _, _ = ctx(request)
    return service.payments(db, business_id=b, business_user_id=bu, user_id=u)


@router.get("/requests", response_model=APIResponse[list[MyRequestRead]])
def my_requests(request: Request, db: Session = Depends(get_db)):
    b, bu, u, _, _ = ctx(request)
    return service.requests(db, business_id=b, business_user_id=bu, user_id=u)


@router.post("/requests", response_model=APIResponse[EmployeeRequestRead])
def create_request(payload: EmployeeRequestCreate, request: Request, db: Session = Depends(get_db)):
    b, bu, u, ip, device = ctx(request)
    return service.create_request(db, payload=payload, business_id=b, business_user_id=bu, user_id=u, ip_address=ip, device_info=device)


@router.get("/messages", response_model=APIResponse[list[MyMessageRead]])
def messages(request: Request, db: Session = Depends(get_db)):
    b, bu, u, _, _ = ctx(request)
    return service.messages(db, business_id=b, business_user_id=bu, user_id=u)


@router.patch("/messages/{notification_id}/read", response_model=APIResponse[MyMessageRead])
def mark_message_read(notification_id: int, request: Request, db: Session = Depends(get_db)):
    b, bu, u, _, _ = ctx(request)
    return service.mark_message_read(db, notification_id=notification_id, business_id=b, business_user_id=bu, user_id=u)
