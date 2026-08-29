from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.models.otp_verification import OTPVerification

from app.domains.identity.authentication.activity_service import authentication_activity_service
from app.domains.identity.authentication.credential_crypto import (
    generate_otp,
    hash_otp,
    hash_password,
    verify_otp,
)
from app.domains.identity.authentication.email_service import email_service
from app.domains.identity.authentication.repository import repository
from app.domains.identity.authentication.schema import (
    OtpRequestRead,
    PasswordResetConfirmRequest,
    PasswordResetRead,
    PasswordResetRequest,
)
from app.security.session_security import session_security


OTP_MINUTES = 5
MAX_OTP_ATTEMPTS = 5


class PasswordResetService:

    def request_reset(
        self,
        db: Session,
        payload: PasswordResetRequest,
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

        otp = generate_otp()
        now = datetime.now(timezone.utc)

        verification = OTPVerification(
            user_id=user.user_id,
            verification_type="PASSWORD_RESET",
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

        email_service.send_password_reset_otp(
            to_email=user.email,
            otp=otp,
            expires_in_minutes=OTP_MINUTES,
        )

        authentication_activity_service.write(
            db,
            action_type="PASSWORD_RESET_CODE_SENT",
            action_status="SUCCESS",
            user_id=user.user_id,
            description="Password reset verification code sent.",
            ip_address=ip_address,
            device_info=device_info,
        )

        db.commit()

        return APIResponse(
            success=True,
            message="Password reset code sent to your email.",
            data=OtpRequestRead(
                email=user.email,
                expires_in_minutes=OTP_MINUTES,
            ),
            error=None,
        )


    def confirm_reset(
        self,
        db: Session,
        payload: PasswordResetConfirmRequest,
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
                message="Invalid password reset request.",
                data=None,
                error="invalid_reset_request",
            )

        verification = repository.get_latest_otp(
            db,
            user.user_id,
            "PASSWORD_RESET",
        )

        if verification is None:
            return APIResponse(
                success=False,
                message="No active password reset code found.",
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
                message="Password reset code expired.",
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
            db.commit()

            return APIResponse(
                success=False,
                message="Invalid verification code.",
                data=None,
                error="invalid_otp",
            )

        credential = repository.get_primary_password_credential(
            db,
            user.user_id,
        )

        if credential is None:
            return APIResponse(
                success=False,
                message="Password credential is not configured.",
                data=None,
                error="password_not_configured",
            )

        credential.password_hash = hash_password(
            payload.new_password
        )
        credential.failed_login_attempt = 0
        credential.locked_until = None

        verification.is_verified = True
        verification.is_used = True
        verification.verified_at = now

        session_security.revoke_all_active_sessions(
            db,
            user_id=user.user_id,
            reason="PASSWORD_RESET",
        )

        authentication_activity_service.write(
            db,
            action_type="PASSWORD_RESET_SUCCESS",
            action_status="SUCCESS",
            user_id=user.user_id,
            description="Password reset completed successfully.",
            ip_address=ip_address,
            device_info=device_info,
        )

        db.commit()

        return APIResponse(
            success=True,
            message="Password reset successfully.",
            data=PasswordResetRead(
                password_reset=True
            ),
            error=None,
        )


password_reset_service = PasswordResetService()
