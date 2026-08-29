from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.core.session import get_db
from app.core.business_context import business_context
from app.domains.reporting.notifications.schema import NotificationRead
from app.domains.reporting.notifications.service import service

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.post("/generate", response_model=APIResponse[dict])
def generate_notifications(request: Request, db: Session = Depends(get_db)):
    b, _, _ = business_context(request)
    return service.generate(db, business_id=b)


@router.get("", response_model=APIResponse[list[NotificationRead]])
def list_notifications(request: Request, unread_only: bool = False, db: Session = Depends(get_db)):
    b, _, _ = business_context(request)
    return service.list(db, business_id=b, unread_only=unread_only)


@router.patch("/{notification_id}/read", response_model=APIResponse[NotificationRead])
def mark_read(notification_id: int, request: Request, db: Session = Depends(get_db)):
    b, _, _ = business_context(request)
    return service.mark_read(db, business_id=b, notification_id=notification_id)


@router.patch("/{notification_id}/close", response_model=APIResponse[NotificationRead])
def close_notification(notification_id: int, request: Request, db: Session = Depends(get_db)):
    b, _, _ = business_context(request)
    return service.close(db, business_id=b, notification_id=notification_id)
