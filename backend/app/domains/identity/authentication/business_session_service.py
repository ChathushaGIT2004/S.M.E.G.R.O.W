from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.models.auth_session import AuthSession

from app.domains.identity.authentication.business_reference import business_reference_service
from app.domains.identity.authentication.schema import BusinessSessionRead
from app.security.session_security import session_security


class BusinessSessionService:

    def select_business(
        self,
        db: Session,
        *,
        temporary_session_id: int,
        switch_ref: str,
        ip_address: str | None = None,
        device_info: dict | None = None,
    ) -> APIResponse:

        temporary_session = db.get(AuthSession, temporary_session_id)
        if temporary_session is None:
            from fastapi import HTTPException
            raise HTTPException(status_code=401, detail="Temporary session no longer exists.")

        session_security.require_temporary_session(
            temporary_session,
            reason="SELECT_BUSINESS",
        )

        resolved = business_reference_service.resolve(
            db,
            session=temporary_session,
            reference=switch_ref,
        )
        business_user = resolved.membership
        business = resolved.business

        new_session, raw_token = session_security.create_business_session(
            db,
            user_id=temporary_session.user_id,
            business_user_id=business_user.business_user_id,
            login_method=temporary_session.login_method,
            ip_address=ip_address,
            device_info=device_info,
            revoke_reason="BUSINESS_SELECTED",
        )

        db.commit()

        return APIResponse(
            success=True,
            message="Business selected successfully.",
            data=BusinessSessionRead(
                session_token=raw_token,
                session_type="BUSINESS",
                business_name=business.name,
                role=business_user.role,
                expires_at=new_session.expires_at,
                next_action="DASHBOARD",
            ),
            error=None,
        )


business_session_service = BusinessSessionService()
