from datetime import datetime, timezone

from fastapi import Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.session import get_db

from app.models.auth_session import AuthSession

from app.security.token_security import hash_session_token


def get_current_session(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> AuthSession:

    if not authorization:
        raise HTTPException(
            status_code=401,
            detail="Authentication required."
        )

    scheme, _, token = authorization.partition(" ")

    if (
        scheme.lower() != "bearer"
        or not token
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid authorization header."
        )

    token_hash = hash_session_token(token)

    auth_session = db.scalar(
        select(AuthSession).where(
            AuthSession.token_hash == token_hash
        )
    )

    if auth_session is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid session."
        )

    if not auth_session.is_active: #type: ignore
        raise HTTPException(
            status_code=401,
            detail="Session is inactive."
        )

    now = datetime.now(timezone.utc)

    expires_at = auth_session.expires_at

    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(
            tzinfo=timezone.utc
        )

    if expires_at <= now: #type: ignore

        auth_session.is_active = False #type: ignore
        auth_session.revoked_reason = "expired" #type: ignore

        db.commit()

        raise HTTPException(
            status_code=401,
            detail="Session expired."
        )

    auth_session.last_seen_at = now #type: ignore

    return auth_session