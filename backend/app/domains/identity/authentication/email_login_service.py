from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.models.otp_verification import OTPVerification

from app.domains.identity.authentication.activity_service import authentication_activity_service
from app.domains.identity.authentication.credential_crypto import (
    generate_otp,
    hash_otp,
    verify_otp,
)
from app.domains.identity.authentication.email_service import email_service
from app.domains.identity.authentication.identity_success_service import identity_success_service
from app.domains.identity.authentication.repository import repository
from app.domains.identity.authentication.schema import (
    EmailLoginRequest,
    EmailLoginVerifyRequest,
    OtpRequestRead,
)


OTP_MINUTES = 5
MAX_OTP_ATTEMPTS = 5


class EmailLoginService:

    def request_code(
        self,
        db: Session,
        payload: EmailLoginRequest,
        *,
        ip_address: str | None = None,
        device_info: dict | None = None,
    ) -> APIResponse:

        user = repository.get_user_by_email(
            db,
            str(payload.email),
        )

        if user is None:
            return APIResponse(
                success=False,
                message="No account exists with this email.",
                data=None,
                error="user_not_found",
            )

        if str(getattr(user, "account_type", "USER")).upper() == "SYSTEM_ADMIN":
            return APIResponse(
                success=False,
                message="Use the SMEGROW System Administration portal for this account.",
                data=None,
                error="system_admin_portal_required",
            )

        if str(user.status).upper() != "ACTIVE":
            return APIResponse(
                success=False,
                message="This account is inactive.",
                data=None,
                error="account_inactive",
            )

        otp = generate_otp()
        now = datetime.now(timezone.utc)

        verification = OTPVerification(
            user_id=user.user_id,
            verification_type="EMAIL_LOGIN",
            destination=user.email,
            otp_hash=hash_otp(otp),
            failed_attempts=0,
            max_attempts=MAX_OTP_ATTEMPTS,
            is_verified=False,
            is_used=False,
            expires_at=(
                now
                + timedelta(minutes=OTP_MINUTES)
            ),
            verified_at=None,
        )

        db.add(verification)
        db.flush()

        # Raw OTP is sent only via email; never returned in API data.
        email_service.send_login_otp(
            to_email=user.email,
            otp=otp,
            expires_in_minutes=OTP_MINUTES,
        )

        authentication_activity_service.write(
            db,
            action_type="EMAIL_LOGIN_CODE_SENT",
            action_status="SUCCESS",
            user_id=user.user_id,
            description="Email login verification code sent.",
            ip_address=ip_address,
            device_info=device_info,
        )

        db.commit()

        return APIResponse(
            success=True,
            message="Verification code sent to your email.",
            data=OtpRequestRead(
                email=user.email,
                expires_in_minutes=OTP_MINUTES,
            ),
            error=None,
        )


    def verify_code(
        self,
        db: Session,
        payload: EmailLoginVerifyRequest,
        *,
        ip_address: str | None = None,
        device_info: dict | None = None,
    ) -> APIResponse:

        user = repository.get_user_by_email(
            db,
            str(payload.email),
        )

        if user is None:
            return APIResponse(
                success=False,
                message="Invalid verification request.",
                data=None,
                error="invalid_email_verification",
            )

        if str(getattr(user, "account_type", "USER")).upper() == "SYSTEM_ADMIN":
            return APIResponse(
                success=False,
                message="Use the SMEGROW System Administration portal for this account.",
                data=None,
                error="system_admin_portal_required",
            )

        verification = repository.get_latest_otp(
            db,
            user.user_id,
            "EMAIL_LOGIN",
        )

        if verification is None:
            return APIResponse(
                success=False,
                message="No active verification code found.",
                data=None,
                error="otp_not_found",
            )

        now = datetime.now(timezone.utc)

        expires_at = verification.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(
                tzinfo=timezone.utc
            )

        if expires_at <= now:
            verification.is_used = True
            db.commit()

            return APIResponse(
                success=False,
                message="Verification code expired.",
                data=None,
                error="otp_expired",
            )

        if (
            verification.failed_attempts
            >= verification.max_attempts
        ):
            verification.is_used = True
            db.commit()

            return APIResponse(
                success=False,
                message="Too many incorrect verification attempts.",
                data=None,
                error="otp_attempt_limit",
            )

        if not verify_otp(
            payload.otp,
            verification.otp_hash,
        ):
            verification.failed_attempts += 1

            authentication_activity_service.write(
                db,
                action_type="LOGIN_EMAIL_OTP_FAILED",
                action_status="FAILED",
                user_id=user.user_id,
                description="Email OTP identity verification failed.",
                failure_reason="Invalid OTP",
                ip_address=ip_address,
                device_info=device_info,
                new_value={
                    "failed_attempts":
                        verification.failed_attempts
                },
            )

            db.commit()

            return APIResponse(
                success=False,
                message="Invalid verification code.",
                data=None,
                error="invalid_otp",
            )

        verification.is_verified = True
        verification.is_used = True
        verification.verified_at = now

        authentication_activity_service.write(
            db,
            action_type="LOGIN_EMAIL_OTP_SUCCESS",
            action_status="SUCCESS",
            user_id=user.user_id,
            description="Email OTP identity verification succeeded.",
            ip_address=ip_address,
            device_info=device_info,
        )

        return identity_success_service.complete(
            db,
            user=user,
            login_method="EMAIL_OTP",
            ip_address=ip_address,
            device_info=device_info,
        )


email_login_service = EmailLoginService()
