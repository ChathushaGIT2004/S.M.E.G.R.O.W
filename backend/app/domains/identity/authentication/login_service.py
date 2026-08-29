from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.domains.identity.authentication.activity_service import authentication_activity_service
from app.domains.identity.authentication.credential_crypto import verify_password
from app.domains.identity.authentication.identity_success_service import identity_success_service
from app.domains.identity.authentication.repository import repository
from app.domains.identity.authentication.schema import PasswordLoginRequest


MAX_FAILED_ATTEMPTS = 5
LOCK_MINUTES = 15


class LoginService:

    def login_with_password(
        self,
        db: Session,
        payload: PasswordLoginRequest,
        *,
        ip_address: str | None = None,
        device_info: dict | None = None,
    ) -> APIResponse:

        user = repository.get_user_by_email(
            db,
            str(payload.email),
        )

        if user is None:
            authentication_activity_service.write(
                db,
                action_type="LOGIN_PASSWORD_FAILED",
                action_status="FAILED",
                description="Password identity verification failed.",
                failure_reason="User not found",
                ip_address=ip_address,
                device_info=device_info,
                new_value={"email": str(payload.email)},
            )
            db.commit()

            return APIResponse(
                success=False,
                message="Invalid email or password.",
                data=None,
                error="invalid_credentials",
            )

        if str(getattr(user, "account_type", "USER")).upper() == "SYSTEM_ADMIN":
            return APIResponse(
                success=False,
                message="Use the SMEGROW System Administration portal for this account.",
                data=None,
                error="system_admin_portal_required",
            )

        if str(user.status).upper() != "ACTIVE":
            authentication_activity_service.write(
                db,
                action_type="LOGIN_PASSWORD_FAILED",
                action_status="FAILED",
                user_id=user.user_id,
                description="Password identity verification failed.",
                failure_reason="User account inactive",
                ip_address=ip_address,
                device_info=device_info,
            )
            db.commit()

            return APIResponse(
                success=False,
                message="This account is inactive.",
                data=None,
                error="account_inactive",
            )

        credential = repository.get_primary_password_credential(
            db,
            user.user_id,
        )

        if credential is None:
            return APIResponse(
                success=False,
                message="Password login is not configured for this account.",
                data=None,
                error="password_not_configured",
            )

        now = datetime.now(timezone.utc)

        if credential.locked_until is not None:
            locked_until = credential.locked_until

            if locked_until.tzinfo is None:
                locked_until = locked_until.replace(
                    tzinfo=timezone.utc
                )

            if locked_until > now:
                return APIResponse(
                    success=False,
                    message="Too many failed attempts. Try again later.",
                    data=None,
                    error="credential_locked",
                )

        if not verify_password(
            payload.password,
            credential.password_hash,
        ):
            credential.failed_login_attempt += 1

            if (
                credential.failed_login_attempt
                >= MAX_FAILED_ATTEMPTS
            ):
                credential.locked_until = (
                    now
                    + timedelta(
                        minutes=LOCK_MINUTES
                    )
                )

            authentication_activity_service.write(
                db,
                action_type="LOGIN_PASSWORD_FAILED",
                action_status="FAILED",
                user_id=user.user_id,
                description="Password identity verification failed.",
                failure_reason="Invalid password",
                ip_address=ip_address,
                device_info=device_info,
                new_value={
                    "failed_login_attempt":
                        credential.failed_login_attempt,
                    "locked_until": (
                        credential.locked_until.isoformat()
                        if credential.locked_until
                        else None
                    ),
                },
            )

            db.commit()

            return APIResponse(
                success=False,
                message="Invalid email or password.",
                data=None,
                error="invalid_credentials",
            )

        credential.failed_login_attempt = 0
        credential.locked_until = None
        credential.last_login = now

        authentication_activity_service.write(
            db,
            action_type="LOGIN_PASSWORD_SUCCESS",
            action_status="SUCCESS",
            user_id=user.user_id,
            description="Password identity verification succeeded.",
            ip_address=ip_address,
            device_info=device_info,
        )

        return identity_success_service.complete(
            db,
            user=user,
            login_method="PASSWORD",
            ip_address=ip_address,
            device_info=device_info,
        )


login_service = LoginService()
