from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.core.session import get_db
from app.models.auth_session import AuthSession

from app.security.manager import security_manager
from app.security.schema import (
    SecurityStatusRead,
    SessionRead,
)
from app.domains.identity.authentication.schema import (
    BusinessSessionRead,
    SwitchBusinessRequest,
)
from app.domains.identity.authentication.business_switch_service import (
    business_switch_service,
)
from app.security.session_security import session_security


router = APIRouter(
    prefix="/security",
    tags=["Security"],
)


def request_meta(
    request: Request,
) -> tuple[str | None, dict]:

    ip_address = (
        request.client.host
        if request.client
        else None
    )

    device_info = {
        "user_agent":
            request.headers.get(
                "user-agent"
            )
    }

    return ip_address, device_info


@router.get(
    "/status",
    response_model=
        APIResponse[SecurityStatusRead],
)
def security_status():

    status = security_manager.status()

    return APIResponse(
        success=True,
        message="Security status retrieved.",
        data=SecurityStatusRead(
            **status
        ),
        error=None,
    )


@router.get(
    "/session",
    response_model=APIResponse[SessionRead],
)
def current_session(
    request: Request,
):

    session: AuthSession = (
        request.state.session
    )

    return APIResponse(
        success=True,
        message="Session is valid.",
        data=SessionRead(
            session_type=session.session_type,
            is_temporary=
                session.is_temporary,
            temporary_reason=
                session.temporary_reason,
            login_method=session.login_method,
            is_active=session.is_active,
            expires_at=session.expires_at,
            last_seen_at=session.last_seen_at,
        ),
        error=None,
    )


@router.post(
    "/session/switch-business",
    response_model=
        APIResponse[BusinessSessionRead],
    deprecated=True,
)
def switch_business(
    payload: SwitchBusinessRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """Compatibility route using the same opaque switch_ref contract.

    New clients should use /api/authentication/switch-business. No internal
    BusinessUser/User ids are accepted from or returned to the browser.
    """
    external_session = request.state.session

    ip_address, device_info = request_meta(request)

    return business_switch_service.switch_business(
        db,
        current_session_id=external_session.session_id,
        switch_ref=payload.switch_ref,
        ip_address=ip_address,
        device_info=device_info,
    )


@router.post(
    "/logout",
    response_model=APIResponse[None],
)
def logout(
    request: Request,
    db: Session = Depends(get_db),
):

    external_session = (
        request.state.session
    )

    current_session = db.get(
        AuthSession,
        external_session.session_id,
    )

    if current_session is not None:

        ip_address, device_info = (
            request_meta(request)
        )

        session_security.revoke_session(
            db,
            current_session,
            reason="LOGOUT",
            ip_address=ip_address,
            device_info=device_info,
        )

    db.commit()

    return APIResponse(
        success=True,
        message="Logout successful.",
        data=None,
        error=None,
    )
