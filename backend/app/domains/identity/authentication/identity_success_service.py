from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.domains.identity.authentication.business_reference import business_reference_service
from app.domains.identity.authentication.schema import BusinessRoleSummary, LoginRead
from app.security.role_security import role_security
from app.security.session_security import session_security


class IdentitySuccessService:

    def complete(
        self,
        db: Session,
        *,
        user,
        login_method: str,
        ip_address: str | None = None,
        device_info: dict | None = None,
    ) -> APIResponse:

        rows = role_security.list_user_roles(db, user.user_id)
        active_rows = []
        for business_user, business in rows:
            if str(business_user.status).upper() != "ACTIVE":
                continue
            if business is not None and str(business.status).upper() != "ACTIVE":
                continue
            active_rows.append((business_user, business))

        reason = "SELECT_BUSINESS" if active_rows else "CREATE_BUSINESS"

        temporary_session, raw_token = session_security.create_temporary_session(
            db,
            user_id=user.user_id,
            login_method=login_method,
            reason=reason,
            ip_address=ip_address,
            device_info=device_info,
        )

        roles: list[BusinessRoleSummary] = []
        for business_user, business in active_rows:
            roles.append(
                BusinessRoleSummary(
                    switch_ref=business_reference_service.issue(
                        temporary_session,
                        int(business_user.business_user_id),
                    ),
                    business_name=business.name if business is not None else None,
                    logo_url=business.logo_url if business is not None else None,
                    role=business_user.role,
                    status=business_user.status,
                )
            )

        db.commit()

        return APIResponse(
            success=True,
            message=(
                "Identity verified. Select a business to continue."
                if roles else
                "Login successful. Create your first business."
            ),
            data=LoginRead(
                user_name=user.name,
                email=user.email,
                session_token=raw_token,
                session_type="TEMPORARY",
                authentication_method=login_method,
                has_business_roles=bool(roles),
                business_roles=roles,
                temporary_reason=reason,
                next_action=reason,
                expires_at=temporary_session.expires_at,
            ),
            error=None,
        )


identity_success_service = IdentitySuccessService()
