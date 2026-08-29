from datetime import datetime, timedelta, timezone
from email.message import EmailMessage

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.core.config import settings
from app.core.session import get_db
from app.core.smtp_service import smtp_delivery_service
from app.domains.identity.authentication.credential_crypto import (
    generate_otp, hash_otp, verify_otp, verify_password,
)
from app.domains.identity.authentication.repository import repository as auth_repository
from app.models.otp_verification import OTPVerification
from app.security.session_security import session_security
from .audit import write_admin_audit
from .schema import AdminLoginRequest, AdminOtpVerifyRequest
from .security import mask_email, require_system_admin

router = APIRouter(prefix="/auth", tags=["System Administrator Authentication"])


def _meta(request: Request):
    return (
        request.client.host if request.client else None,
        {"user_agent": request.headers.get("user-agent")},
    )


@router.post("/login")
def login(payload: AdminLoginRequest, request: Request, db: Session = Depends(get_db)):
    ip, device = _meta(request)
    email = str(payload.email).strip().lower()
    user = auth_repository.get_user_by_email(db, email)
    generic = APIResponse(success=False, message="Invalid administrator credentials.", data=None, error="invalid_admin_credentials")
    if user is None or str(getattr(user, "account_type", "USER")).upper() != "SYSTEM_ADMIN":
        return generic
    if str(user.status).upper() != "ACTIVE":
        return APIResponse(success=False, message="Administrator account is inactive.", data=None, error="admin_inactive")
    credential = auth_repository.get_primary_password_credential(db, user.user_id)
    if credential is None or not verify_password(payload.password, credential.password_hash):
        if credential is not None:
            credential.failed_login_attempt = int(credential.failed_login_attempt or 0) + 1
        write_admin_audit(db, admin_user_id=user.user_id, action="LOGIN_PASSWORD_FAILED", description="System administrator password verification failed.", status="FAILED", ip_address=ip)
        db.commit()
        return generic

    credential.failed_login_attempt = 0
    credential.locked_until = None
    code = generate_otp()
    now = datetime.now(timezone.utc)
    otp = OTPVerification(
        user_id=user.user_id,
        verification_type="SYSTEM_ADMIN_LOGIN",
        destination=user.email,
        otp_hash=hash_otp(code),
        max_attempts=5,
        failed_attempts=0,
        is_verified=False,
        is_used=False,
        expires_at=now + timedelta(minutes=int(settings.SYSTEM_ADMIN_OTP_MINUTES)),
    )
    db.add(otp)
    db.flush()

    message = EmailMessage()
    message["To"] = user.email
    message["Subject"] = "SMEGROW System Administrator verification code"
    message.set_content(
        f"Your SMEGROW System Administrator verification code is {code}.\n\n"
        f"It expires in {settings.SYSTEM_ADMIN_OTP_MINUTES} minutes.\n"
        "If you did not attempt to sign in, do not share this code."
    )
    delivered = True
    delivery_error = None
    try:
        smtp_delivery_service.send_message(message)
    except Exception as exc:
        delivered = False
        delivery_error = str(exc)
        if not bool(settings.SYSTEM_ADMIN_DEV_OTP):
            db.rollback()
            raise HTTPException(status_code=503, detail="Administrator OTP email could not be delivered.") from exc

    write_admin_audit(db, admin_user_id=user.user_id, action="OTP_ISSUED", description="System administrator OTP challenge issued.", new_value={"email": mask_email(user.email), "delivered": delivered}, ip_address=ip)
    db.commit()
    data = {"challenge_id": otp.otp_id, "email": mask_email(user.email), "expires_at": otp.expires_at, "email_delivered": delivered}
    if bool(settings.SYSTEM_ADMIN_DEV_OTP):
        data["development_otp"] = code
        data["delivery_error"] = delivery_error
    return APIResponse(success=True, message="Verification code sent.", data=data, error=None)


@router.post("/verify-otp")
def verify(payload: AdminOtpVerifyRequest, request: Request, db: Session = Depends(get_db)):
    ip, device = _meta(request)
    otp = db.get(OTPVerification, payload.challenge_id)
    if otp is None or otp.verification_type != "SYSTEM_ADMIN_LOGIN" or otp.is_used:
        raise HTTPException(status_code=400, detail="Invalid or expired administrator challenge.")
    now = datetime.now(timezone.utc)
    expires = otp.expires_at.replace(tzinfo=timezone.utc) if otp.expires_at.tzinfo is None else otp.expires_at
    if expires <= now:
        raise HTTPException(status_code=400, detail="Administrator verification code expired.")
    if otp.failed_attempts >= otp.max_attempts:
        raise HTTPException(status_code=423, detail="Administrator verification challenge is locked.")
    if not verify_otp(payload.code, otp.otp_hash):
        otp.failed_attempts += 1
        db.commit()
        raise HTTPException(status_code=400, detail="Incorrect verification code.")
    user = auth_repository.get_user_by_id(db, otp.user_id)
    if user is None or str(getattr(user, "account_type", "USER")).upper() != "SYSTEM_ADMIN":
        raise HTTPException(status_code=403, detail="System administrator privileges required.")
    otp.is_verified = True
    otp.is_used = True
    otp.verified_at = now
    session, raw_token = session_security.create_system_admin_session(db, user_id=user.user_id, ip_address=ip, device_info=device)
    write_admin_audit(db, admin_user_id=user.user_id, action="LOGIN_SUCCESS", description="System administrator completed password and OTP authentication.", ip_address=ip)
    db.commit()
    return APIResponse(success=True, message="System administrator authenticated.", data={"session_token": raw_token, "session_type": "SYSTEM_ADMIN", "expires_at": session.expires_at, "name": user.name, "email": user.email}, error=None)


@router.get("/me")
def me(request: Request, db: Session = Depends(get_db)):
    session, user = require_system_admin(request, db)
    return APIResponse(success=True, message="Administrator session active.", data={"user_id": user.user_id, "name": user.name, "email": user.email, "session_type": session.session_type, "expires_at": session.expires_at}, error=None)


@router.post("/logout")
def logout(request: Request, db: Session = Depends(get_db)):
    session, user = require_system_admin(request, db)
    session.is_active = False
    session.logged_out_at = datetime.now(timezone.utc)
    session.revoked_reason = "SYSTEM_ADMIN_LOGOUT"
    write_admin_audit(db, admin_user_id=user.user_id, action="LOGOUT", description="System administrator logged out.", ip_address=request.client.host if request.client else None)
    db.commit()
    return APIResponse(success=True, message="Logged out.", data=None, error=None)
