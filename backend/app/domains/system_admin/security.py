from fastapi import HTTPException, Request
from sqlalchemy.orm import Session

from app.models.auth_session import AuthSession
from app.models.user import User
from app.security.session_security import session_security


def require_system_admin(request: Request, db: Session) -> tuple[AuthSession, User]:
    external = getattr(request.state, "session", None)
    if external is None:
        raise HTTPException(status_code=401, detail="System administrator authentication required.")
    session = db.get(AuthSession, external.session_id)
    if session is None:
        raise HTTPException(status_code=401, detail="System administrator session not found.")
    session_security.require_system_admin_session(session)
    user = db.get(User, session.user_id)
    if user is None or str(user.status).upper() != "ACTIVE":
        raise HTTPException(status_code=403, detail="System administrator account is inactive.")
    if str(getattr(user, "account_type", "USER")).upper() != "SYSTEM_ADMIN":
        raise HTTPException(status_code=403, detail="System administrator privileges required.")
    return session, user


def mask_email(email: str | None) -> str:
    value = str(email or "").strip()
    if "@" not in value:
        return "hidden"
    local, domain = value.split("@", 1)
    if len(local) <= 2:
        masked = (local[:1] or "*") + "*"
    else:
        masked = local[0] + ("*" * min(5, len(local) - 2)) + local[-1]
    return f"{masked}@{domain}"
