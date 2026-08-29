from dataclasses import dataclass, field
from typing import Any

from fastapi import Request
from sqlalchemy.orm import Session


@dataclass
class SecurityContext:
    request: Request
    db: Session
    method: str
    path: str
    module: str | None = None

    session: Any | None = None
    business_user: Any | None = None
    permission: str | None = None

    is_public: bool = False
    allowed: bool = True

    metadata: dict[str, Any] = field(
        default_factory=dict
    )
