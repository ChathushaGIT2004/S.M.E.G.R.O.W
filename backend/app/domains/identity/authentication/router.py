from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.core.session import get_db
from app.models.auth_session import AuthSession

from app.domains.identity.authentication.business_session_service import business_session_service
from app.domains.identity.authentication.credential_service import credential_service
from app.domains.identity.authentication.email_login_service import email_login_service
from app.domains.identity.authentication.login_service import login_service
from app.domains.identity.authentication.password_reset_service import password_reset_service
from app.domains.identity.authentication.schema import (
    AuthCredentialCreate,
    AuthCredentialRead,
    AuthCredentialUpdate,
    BusinessSelectRequest,
    BusinessSessionRead,
    BusinessSwitchOptionRead,
    BusinessSwitchOptionsRead,
    EmailLoginRequest,
    EmailLoginVerifyRequest,
    LoginRead,
    OtpRequestRead,
    PasswordLoginRequest,
    PasswordResetConfirmRequest,
    PasswordResetRead,
    PasswordResetRequest,
    SwitchBusinessRequest,
)

from app.domains.identity.authentication.business_switch_service import business_switch_service
from app.domains.identity.authentication.business_reference import business_reference_service
from app.security.session_security import session_security

 


router = APIRouter(
    prefix="/authentication",
    tags=["Authentication"],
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


@router.post(
    "/credentials",
    response_model=
        APIResponse[AuthCredentialRead],
)
def create_password_credential(
    payload: AuthCredentialCreate,
    db: Session = Depends(get_db),
):
    credential = credential_service.create(
        db,
        payload,
    )

    db.commit()
    db.refresh(credential)

    return APIResponse(
        success=True,
        message=(
            "Password credential created "
            "successfully."
        ),
        data=AuthCredentialRead.model_validate(
            credential
        ),
        error=None,
    )


@router.put(
    "/credentials/{credential_id}",
    response_model=
        APIResponse[AuthCredentialRead],
)
def update_password_credential(
    credential_id: int,
    payload: AuthCredentialUpdate,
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

    credential = credential_service.update(
        db,
        current_session,
        credential_id,
        payload,
    )

    db.commit()
    db.refresh(credential)

    return APIResponse(
        success=True,
        message=(
            "Password updated successfully. "
            "Active session revoked."
        ),
        data=AuthCredentialRead.model_validate(
            credential
        ),
        error=None,
    )


@router.delete(
    "/credentials/{credential_id}",
    response_model=APIResponse[None],
)
def delete_password_credential(
    credential_id: int,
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

    credential_service.delete(
        db,
        current_session,
        credential_id,
    )

    db.commit()

    return APIResponse(
        success=True,
        message="Password credential deleted.",
        data=None,
        error=None,
    )


@router.post(
    "/login/password",
    response_model=APIResponse[LoginRead],
)
def login_with_password(
    payload: PasswordLoginRequest,
    request: Request,
    db: Session = Depends(get_db),
):

    ip_address, device_info = (
        request_meta(request)
    )

    return login_service.login_with_password(
        db,
        payload,
        ip_address=ip_address,
        device_info=device_info,
    )


@router.post(
    "/login/email/request",
    response_model=APIResponse[OtpRequestRead],
)
def request_email_login(
    payload: EmailLoginRequest,
    request: Request,
    db: Session = Depends(get_db),
):

    ip_address, device_info = (
        request_meta(request)
    )

    return email_login_service.request_code(
        db,
        payload,
        ip_address=ip_address,
        device_info=device_info,
    )


@router.post(
    "/login/email/verify",
    response_model=APIResponse[LoginRead],
)
def verify_email_login(
    payload: EmailLoginVerifyRequest,
    request: Request,
    db: Session = Depends(get_db),
):

    ip_address, device_info = (
        request_meta(request)
    )

    return email_login_service.verify_code(
        db,
        payload,
        ip_address=ip_address,
        device_info=device_info,
    )


# TEMPORARY SELECT_BUSINESS session required.
@router.post(
    "/select-business",
    response_model=
        APIResponse[BusinessSessionRead],
)
def select_business(
    payload: BusinessSelectRequest,
    request: Request,
    db: Session = Depends(get_db),
):

    external_session = (
        request.state.session
    )

    ip_address, device_info = (
        request_meta(request)
    )

    return business_session_service.select_business(
        db,
        temporary_session_id=
            external_session.session_id,
        switch_ref=
            payload.switch_ref,
        ip_address=ip_address,
        device_info=device_info,
    )


@router.post(
    "/password-reset/request",
    response_model=APIResponse[OtpRequestRead],
)
def request_password_reset(
    payload: PasswordResetRequest,
    request: Request,
    db: Session = Depends(get_db),
):

    ip_address, device_info = (
        request_meta(request)
    )

    return password_reset_service.request_reset(
        db,
        payload,
        ip_address=ip_address,
        device_info=device_info,
    )


@router.post(
    "/password-reset/confirm",
    response_model=
        APIResponse[PasswordResetRead],
)
def confirm_password_reset(
    payload: PasswordResetConfirmRequest,
    request: Request,
    db: Session = Depends(get_db),
):

    ip_address, device_info = (
        request_meta(request)
    )

    return password_reset_service.confirm_reset(
        db,
        payload,
        ip_address=ip_address,
        device_info=device_info,
    )

@router.get(
    "/switch-options",
    response_model=APIResponse[BusinessSwitchOptionsRead],
)
def switch_options(
    request: Request,
    db: Session = Depends(get_db),
):
    """List immediately switchable workspaces for this authenticated session.

    This belongs to Authentication because switching creates a new authenticated
    business session.  The browser receives only opaque ``switch_ref`` values;
    integer BusinessUser/Business ids remain internal.
    """
    external_session = request.state.session
    current_session = db.get(AuthSession, external_session.session_id)
    if current_session is None:
        from fastapi import HTTPException
        raise HTTPException(status_code=401, detail="Current session no longer exists.")

    session_security.require_business_session(current_session)

    current_membership_id = int(current_session.selected_business_user_id or 0)
    rows = business_reference_service.list_active_memberships(db, current_session)
    items = [
        BusinessSwitchOptionRead(
            switch_ref=business_reference_service.issue(
                current_session,
                int(membership.business_user_id),
            ),
            business_name=business.name,
            logo_url=business.logo_url,
            industry=business.industry,
            role=membership.role,
            status=business.status,
            is_current=int(membership.business_user_id) == current_membership_id,
        )
        for membership, business in rows
    ]

    return APIResponse(
        success=True,
        message="Business switch options retrieved successfully.",
        data=BusinessSwitchOptionsRead(items=items, total=len(items)),
        error=None,
    )


@router.post(
    "/switch-business",
    response_model=APIResponse[BusinessSessionRead],
)
def switch_business(
    payload: SwitchBusinessRequest,
    request: Request,
    db: Session = Depends(get_db),
):

    # The SecurityMiddleware already verified
    # the current session token.
    external_session = (
        request.state.session
    )


    ip_address, device_info = (
        request_meta(request)
    )


    return business_switch_service.switch_business(
        db,

        current_session_id=
            external_session.session_id,

        switch_ref=
            payload.switch_ref,

        ip_address=
            ip_address,

        device_info=
            device_info,
    )
