from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.auth_credential import AuthCredential
from app.models.auth_session import AuthSession

from app.domains.identity.authentication.credential_crypto import hash_password
from app.domains.identity.authentication.repository import repository
from app.domains.identity.authentication.schema import (
    AuthCredentialCreate,
    AuthCredentialUpdate,
)
from app.security.session_security import session_security


class CredentialService:

    def create(
        self,
        db: Session,
        payload: AuthCredentialCreate,
    ) -> AuthCredential:

        user = repository.get_user_by_id(
            db,
            payload.user_id,
        )

        if user is None:
            raise HTTPException(
                status_code=404,
                detail="User not found.",
            )

        existing = repository.get_primary_password_credential(
            db,
            payload.user_id,
        )

        if existing is not None:
            raise HTTPException(
                status_code=409,
                detail="Password credential already exists for this user.",
            )

        credential = AuthCredential(
            user_id=payload.user_id,
            password_hash=hash_password(
                payload.password
            ),
            password_salt=None,
            is_primary=True,
            is_verified=False,
            failed_login_attempt=0,
            locked_until=None,
        )

        db.add(credential)
        db.flush()
        db.refresh(credential)

        return credential


    def get(
        self,
        db: Session,
        credential_id: int,
    ) -> AuthCredential:

        credential = repository.get_credential_by_id(
            db,
            credential_id,
        )

        if credential is None:
            raise HTTPException(
                status_code=404,
                detail="Authentication credential not found.",
            )

        return credential


    def update(
        self,
        db: Session,
        auth_session: AuthSession,
        credential_id: int,
        payload: AuthCredentialUpdate,
    ) -> AuthCredential:

        credential = self.get(
            db,
            credential_id,
        )

        if credential.user_id != auth_session.user_id:
            raise HTTPException(
                status_code=403,
                detail="This credential does not belong to the logged-in user.",
            )

        credential.password_hash = hash_password(
            payload.password
        )
        credential.failed_login_attempt = 0
        credential.locked_until = None

        # Changing password invalidates the current session.
        session_security.revoke_all_active_sessions(
            db,
            user_id=auth_session.user_id,
            reason="PASSWORD_CHANGED",
        )

        db.flush()
        return credential


    def delete(
        self,
        db: Session,
        auth_session: AuthSession,
        credential_id: int,
    ) -> None:

        credential = self.get(
            db,
            credential_id,
        )

        if credential.user_id != auth_session.user_id:
            raise HTTPException(
                status_code=403,
                detail="This credential does not belong to the logged-in user.",
            )

        db.delete(credential)

        session_security.revoke_all_active_sessions(
            db,
            user_id=auth_session.user_id,
            reason="CREDENTIAL_DELETED",
        )

        db.flush()


credential_service = CredentialService()
