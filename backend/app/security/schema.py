from datetime import datetime

from pydantic import BaseModel


class SecurityStatusRead(BaseModel):
    security_enabled: bool
    features: dict[str, bool]


class SessionRead(BaseModel):
    # Public session status deliberately excludes database primary keys.
    session_type: str
    is_temporary: bool
    temporary_reason: str | None = None

    login_method: str
    is_active: bool

    expires_at: datetime
    last_seen_at: datetime | None = None
