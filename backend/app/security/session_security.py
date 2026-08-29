from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.auth_session import AuthSession

from app.security.activity import security_activity
from app.security.repository import repository
from app.security.token_security import (
    generate_session_token,
    hash_session_token,
)


TEMPORARY_SESSION_MINUTES = 15
BUSINESS_SESSION_HOURS = 12
BUSINESS_IDLE_TIMEOUT_MINUTES = 60
SYSTEM_ADMIN_SESSION_HOURS = 8
SYSTEM_ADMIN_IDLE_TIMEOUT_MINUTES = 30


class SessionSecurity:

    # ============================================================
    # ONE ACTIVE SESSION PER USER
    # ============================================================

    def revoke_all_active_sessions(
        self,
        db: Session,
        *,
        user_id: int,
        reason: str,
    ) -> None:

        now = datetime.now(timezone.utc)

        active_sessions = db.scalars(
            select(AuthSession)
            .where(
                AuthSession.user_id == user_id,
                AuthSession.is_active.is_(True),
            )
            .with_for_update()
        ).all()

        for session in active_sessions:
            session.is_active = False
            session.logged_out_at = now
            session.revoked_reason = reason

            security_activity.write(
                db,
                action_type="SESSION_REVOKED",
                action_status="SUCCESS",
                session=session,
                description="Active session revoked.",
                new_value={"reason": reason},
            )

        db.flush()


    # ============================================================
    # TEMPORARY SESSION
    # ============================================================

    def create_temporary_session(
        self,
        db: Session,
        *,
        user_id: int,
        login_method: str,
        reason: str,
        ip_address: str | None = None,
        device_info: dict | None = None,
    ) -> tuple[AuthSession, str]:

        if reason not in {
            "CREATE_BUSINESS",
            "SELECT_BUSINESS",
        }:
            raise ValueError(
                "Invalid temporary session reason."
            )

        self.revoke_all_active_sessions(
            db,
            user_id=user_id,
            reason="REPLACED_BY_NEW_LOGIN",
        )

        raw_token = generate_session_token()
        now = datetime.now(timezone.utc)

        session = AuthSession(
            user_id=user_id,
            selected_business_user_id=None,
            token_hash=hash_session_token(
                raw_token
            ),
            login_method=login_method,
            session_type="TEMPORARY",
            is_temporary=True,
            temporary_reason=reason,
            is_active=True,
            expires_at=(
                now
                + timedelta(
                    minutes=TEMPORARY_SESSION_MINUTES
                )
            ),
            last_seen_at=now,
            logged_out_at=None,
            revoked_reason=None,
            ip_address=ip_address,
            device_info=device_info,
        )

        db.add(session)
        db.flush()
        db.refresh(session)

        security_activity.write(
            db,
            action_type="TEMPORARY_SESSION_CREATED",
            action_status="SUCCESS",
            session=session,
            description="Temporary authenticated session created.",
            ip_address=ip_address,
            device_info=device_info,
            new_value={
                "temporary_reason": reason,
                "expires_at":
                    session.expires_at.isoformat(),
            },
        )

        return session, raw_token


    # ============================================================
    # BUSINESS SESSION
    # ============================================================

    def create_business_session(
        self,
        db: Session,
        *,
        user_id: int,
        business_user_id: int,
        login_method: str,
        ip_address: str | None = None,
        device_info: dict | None = None,
        revoke_reason: str = "BUSINESS_SESSION_CREATED",
    ) -> tuple[AuthSession, str]:

        # Revoke temporary/current business session before insert.
        self.revoke_all_active_sessions(
            db,
            user_id=user_id,
            reason=revoke_reason,
        )

        raw_token = generate_session_token()
        now = datetime.now(timezone.utc)

        session = AuthSession(
            user_id=user_id,
            selected_business_user_id=
                business_user_id,
            token_hash=hash_session_token(
                raw_token
            ),
            login_method=login_method,
            session_type="BUSINESS",
            is_temporary=False,
            temporary_reason=None,
            is_active=True,
            expires_at=(
                now
                + timedelta(
                    hours=BUSINESS_SESSION_HOURS
                )
            ),
            last_seen_at=now,
            logged_out_at=None,
            revoked_reason=None,
            ip_address=ip_address,
            device_info=device_info,
        )

        db.add(session)
        db.flush()
        db.refresh(session)

        security_activity.write(
            db,
            action_type="BUSINESS_SESSION_CREATED",
            action_status="SUCCESS",
            session=session,
            business_user_id=business_user_id,
            description="Business-scoped session created.",
            ip_address=ip_address,
            device_info=device_info,
            new_value={
                "business_user_id":
                    business_user_id,
                "expires_at":
                    session.expires_at.isoformat(),
            },
        )

        return session, raw_token


    # ============================================================
    # SYSTEM ADMIN SESSION
    # ============================================================

    def create_system_admin_session(
        self,
        db: Session,
        *,
        user_id: int,
        ip_address: str | None = None,
        device_info: dict | None = None,
    ) -> tuple[AuthSession, str]:
        self.revoke_all_active_sessions(
            db, user_id=user_id, reason="SYSTEM_ADMIN_LOGIN"
        )
        raw_token = generate_session_token()
        now = datetime.now(timezone.utc)
        session = AuthSession(
            user_id=user_id,
            selected_business_user_id=None,
            token_hash=hash_session_token(raw_token),
            login_method="PASSWORD_OTP",
            session_type="SYSTEM_ADMIN",
            is_temporary=False,
            temporary_reason=None,
            is_active=True,
            expires_at=now + timedelta(hours=SYSTEM_ADMIN_SESSION_HOURS),
            last_seen_at=now,
            ip_address=ip_address,
            device_info=device_info,
        )
        db.add(session)
        db.flush()
        db.refresh(session)
        security_activity.write(
            db, action_type="SYSTEM_ADMIN_SESSION_CREATED",
            action_status="SUCCESS", session=session,
            description="System administrator session created.",
            ip_address=ip_address, device_info=device_info,
        )
        return session, raw_token

    def require_system_admin_session(self, session: AuthSession) -> None:
        if (
            session.session_type != "SYSTEM_ADMIN"
            or session.is_temporary
            or not session.is_active
            or session.selected_business_user_id is not None
        ):
            raise HTTPException(status_code=403, detail="System administrator session required.")

    # ============================================================
    # VALIDATION
    # ============================================================

    def validate_session(
        self,
        db: Session,
        raw_token: str,
    ) -> AuthSession:

        session = repository.get_session_by_hash(
            db,
            hash_session_token(
                raw_token
            ),
        )

        if session is None:
            raise HTTPException(
                status_code=401,
                detail="Invalid session.",
            )

        if not session.is_active:
            raise HTTPException(
                status_code=401,
                detail="Session is inactive.",
            )

        now = datetime.now(timezone.utc)

        expires_at = session.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(
                tzinfo=timezone.utc
            )

        if expires_at <= now:
            session.is_active = False
            session.logged_out_at = now
            session.revoked_reason = "EXPIRED"
            db.flush()

            raise HTTPException(
                status_code=401,
                detail="Session expired.",
            )

        # Idle timeout applies to long-lived business/admin sessions.
        if (
            session.session_type in {"BUSINESS", "SYSTEM_ADMIN"}
            and session.last_seen_at is not None
        ):
            last_seen = session.last_seen_at

            if last_seen.tzinfo is None:
                last_seen = last_seen.replace(
                    tzinfo=timezone.utc
                )

            if (
                last_seen
                + timedelta(
                    minutes=(
                        SYSTEM_ADMIN_IDLE_TIMEOUT_MINUTES
                        if session.session_type == "SYSTEM_ADMIN"
                        else BUSINESS_IDLE_TIMEOUT_MINUTES
                    )
                )
                <= now
            ):
                session.is_active = False
                session.logged_out_at = now
                session.revoked_reason = (
                    "IDLE_TIMEOUT"
                )
                db.flush()

                raise HTTPException(
                    status_code=401,
                    detail=(
                        "Session expired due "
                        "to inactivity."
                    ),
                )

        session.last_seen_at = now
        db.flush()

        return session


    def require_temporary_session(
        self,
        session: AuthSession,
        *,
        reason: str | None = None,
    ) -> None:

        if (
            session.session_type != "TEMPORARY"
            or not session.is_temporary
            or not session.is_active
        ):
            raise HTTPException(
                status_code=403,
                detail="Temporary session required.",
            )

        if (
            reason is not None
            and session.temporary_reason != reason
        ):
            raise HTTPException(
                status_code=403,
                detail=(
                    "This temporary session "
                    "does not permit this operation."
                ),
            )


    def require_business_creation_session(
        self,
        session: AuthSession,
    ) -> None:
        """Allow an authenticated user to create a business.

        Business creation is valid from either:
        - a normal BUSINESS session, or
        - a TEMPORARY identity session whose reason is CREATE_BUSINESS
          or SELECT_BUSINESS.

        SELECT_BUSINESS is intentionally accepted because users who already
        belong to one or more businesses may choose "Create new business"
        from the post-login business chooser without selecting an existing
        business first.
        """

        if session.session_type == "BUSINESS":
            self.require_business_session(session)
            return

        self.require_temporary_session(session)

        if session.temporary_reason not in {
            "CREATE_BUSINESS",
            "SELECT_BUSINESS",
        }:
            raise HTTPException(
                status_code=403,
                detail=(
                    "This temporary session "
                    "does not permit business creation."
                ),
            )


    def require_business_session(
        self,
        session: AuthSession,
    ) -> None:

        if (
            session.session_type != "BUSINESS"
            or session.is_temporary
            or session.selected_business_user_id
                is None
        ):
            raise HTTPException(
                status_code=403,
                detail="Business session required.",
            )


    def revoke_session(
        self,
        db: Session,
        session: AuthSession,
        *,
        reason: str = "LOGOUT",
        ip_address: str | None = None,
        device_info: dict | None = None,
    ) -> None:

        session.is_active = False
        session.logged_out_at = (
            datetime.now(timezone.utc)
        )
        session.revoked_reason = reason

        security_activity.write(
            db,
            action_type="SESSION_REVOKED",
            action_status="SUCCESS",
            session=session,
            description="Session revoked.",
            ip_address=ip_address,
            device_info=device_info,
            new_value={"reason": reason},
        )

        db.flush()


session_security = SessionSecurity()
