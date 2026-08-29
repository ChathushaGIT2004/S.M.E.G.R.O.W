from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.models.auth_session import AuthSession

from app.domains.identity.authentication.schema import (
    BusinessSessionRead,
)

from app.domains.identity.authentication.business_reference import business_reference_service

from app.security.session_security import (
    session_security,
)


class BusinessSwitchService:

    def switch_business(
        self,
        db: Session,
        *,
        current_session_id: int,
        switch_ref: str,
        ip_address: str | None = None,
        device_info: dict | None = None,
    ) -> APIResponse:

        # ========================================================
        # STEP 1
        # LOAD CURRENT SESSION INTO THIS DB SESSION
        # ========================================================

        current_session = db.get(
            AuthSession,
            current_session_id,
        )


        if current_session is None:

            from fastapi import HTTPException

            raise HTTPException(
                status_code=401,
                detail="Current session no longer exists.",
            )


        # ========================================================
        # STEP 2
        # CURRENT SESSION MUST BE A REAL BUSINESS SESSION
        # ========================================================

        session_security.require_business_session(
            current_session
        )


        # ========================================================
        # STEP 3
        # VERIFY TARGET BUSINESS USER
        #
        # Security checks:
        # - BusinessUser exists
        # - belongs to same user
        # - BusinessUser ACTIVE
        # - Business ACTIVE
        # ========================================================

        resolved = business_reference_service.resolve(
            db,
            session=current_session,
            reference=switch_ref,
        )
        business_user = resolved.membership
        business = resolved.business


        # ========================================================
        # STEP 4
        # KEEP ORIGINAL LOGIN METHOD
        # ========================================================

        login_method = (
            current_session.login_method
        )


        # ========================================================
        # STEP 5
        # CREATE NEW BUSINESS SESSION
        #
        # create_business_session() automatically:
        # - revokes current active session
        # - creates a new token
        # - creates new AuthSession
        # ========================================================

        new_session, raw_token = (
            session_security.create_business_session(
                db,

                user_id=
                    current_session.user_id,

                business_user_id=
                    business_user.business_user_id,

                login_method=
                    login_method,

                ip_address=
                    ip_address,

                device_info=
                    device_info,

                revoke_reason=
                    "BUSINESS_SWITCH",
            )
        )


        # ========================================================
        # STEP 6
        # COMMIT
        # ========================================================

        db.commit()


        # ========================================================
        # STEP 7
        # RETURN NEW BUSINESS SESSION
        # ========================================================

        return APIResponse(

            success=True,

            message=(
                "Business switched successfully. "
                "A new business session was created."
            ),

            data=BusinessSessionRead(

                session_token=
                    raw_token,

                session_type=
                    "BUSINESS",

                business_name=
                    business.name,

                role=
                    business_user.role,

                expires_at=
                    new_session.expires_at,

                next_action=
                    "DASHBOARD",
            ),

            error=None,
        )


business_switch_service = BusinessSwitchService()
