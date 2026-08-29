"""Opaque business-switch references.

The browser never needs SMEGROW's integer BusinessUser primary key in order to
switch workspaces.  This module turns a membership id into a session-bound,
user-bound HMAC reference such as::

    sw_E-dkT0C9jY2V4m... 

The reference is intentionally *not* reversible.  Resolution is performed by
recomputing the HMAC for the authenticated user's active memberships and using
constant-time comparison.  Database integer ids remain internal.

Important: opacity is defense-in-depth, not the authorization boundary.  The
switch service must still verify the bearer session and membership ownership.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
from dataclasses import dataclass

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.business import Business
from app.models.business_user import BusinessUser


_REFERENCE_PREFIX = "sw_"
_REFERENCE_CONTEXT = b"SMEGROW:BUSINESS_SWITCH_REFERENCE:v1"
_DIGEST_BYTES = 24  # 192-bit opaque value; comfortably above enumeration needs.


@dataclass(frozen=True)
class ResolvedBusinessSwitch:
    membership: BusinessUser
    business: Business


class BusinessSwitchReference:
    @staticmethod
    def _secret() -> bytes:
        value = str(settings.SECRET_KEY or "")
        if len(value) < 16:
            # SECRET_KEY is already required by the application.  Refuse to
            # silently create weak opaque references if it is misconfigured.
            raise RuntimeError("SECRET_KEY must be configured for switch references.")
        return value.encode("utf-8")

    def issue(
        self,
        *,
        user_id: int,
        session_id: int,
        business_user_id: int,
    ) -> str:
        message = (
            _REFERENCE_CONTEXT
            + b":"
            + str(int(user_id)).encode("ascii")
            + b":"
            + str(int(session_id)).encode("ascii")
            + b":"
            + str(int(business_user_id)).encode("ascii")
        )
        digest = hmac.new(
            self._secret(),
            message,
            hashlib.sha256,
        ).digest()[:_DIGEST_BYTES]
        encoded = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
        return _REFERENCE_PREFIX + encoded

    @staticmethod
    def _looks_valid(reference: str) -> bool:
        if not isinstance(reference, str):
            return False
        if not reference.startswith(_REFERENCE_PREFIX):
            return False
        token = reference[len(_REFERENCE_PREFIX):]
        # 24 bytes base64url without padding => 32 chars.
        return len(token) == 32 and all(
            c.isalnum() or c in "-_" for c in token
        )

    def resolve(
        self,
        db: Session,
        *,
        user_id: int,
        session_id: int,
        reference: str,
    ) -> ResolvedBusinessSwitch:
        """Resolve a switch ref only within the authenticated user's memberships.

        No integer id is accepted from the request.  A forged/old/reference
        belonging to another user or session gets the same generic 403.
        """

        if not self._looks_valid(reference):
            raise HTTPException(
                status_code=403,
                detail="Invalid or expired business switch reference.",
            )

        rows = db.execute(
            select(BusinessUser, Business)
            .join(
                Business,
                Business.business_id == BusinessUser.business_id,
            )
            .where(BusinessUser.user_id == int(user_id))
            .order_by(BusinessUser.business_user_id.asc())
        ).all()

        for membership, business in rows:
            expected = self.issue(
                user_id=int(user_id),
                session_id=int(session_id),
                business_user_id=int(membership.business_user_id),
            )
            if not hmac.compare_digest(expected, reference):
                continue

            if str(membership.status).upper() != "ACTIVE":
                raise HTTPException(
                    status_code=403,
                    detail="Business access is inactive.",
                )
            if str(business.status).upper() != "ACTIVE":
                raise HTTPException(
                    status_code=403,
                    detail="Business is inactive.",
                )

            return ResolvedBusinessSwitch(
                membership=membership,
                business=business,
            )

        raise HTTPException(
            status_code=403,
            detail="Invalid or expired business switch reference.",
        )


business_switch_reference = BusinessSwitchReference()
