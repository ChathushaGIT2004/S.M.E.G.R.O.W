"""Opaque authentication-domain references for business membership selection.

SMEGROW never needs to expose the integer ``BusinessUser.business_user_id`` to
the browser for login business selection or workspace switching.  The
reference is an HMAC bound to the authenticated AuthSession.

The HMAC key is derived from ``AuthSession.token_hash``.  That hash is already
the SHA-256 digest of SMEGROW's high-entropy random session token, so no second
application secret or ``SECRET_KEY`` dependency is introduced.  A reference
created for one login/business session is invalid in every other session.

Opacity is defense-in-depth.  Authorization is still enforced by verifying
the bearer session, same user, ACTIVE BusinessUser membership, and ACTIVE
business before a new business session is created.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
from dataclasses import dataclass

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.auth_session import AuthSession
from app.models.business import Business
from app.models.business_user import BusinessUser

_REFERENCE_PREFIX = "sw_"
_REFERENCE_CONTEXT = b"SMEGROW:AUTHENTICATION:BUSINESS_REFERENCE:v2"
_DIGEST_BYTES = 24


@dataclass(frozen=True)
class ResolvedBusinessReference:
    membership: BusinessUser
    business: Business


class BusinessReferenceService:
    @staticmethod
    def _key(session: AuthSession) -> bytes:
        """Return a strong session-specific HMAC key.

        ``token_hash`` is SHA-256(session_token).  Session tokens are generated
        with ``secrets.token_urlsafe(48)``, so the stored digest has enough
        entropy to safely key these short-lived opaque references.
        """
        token_hash = str(getattr(session, "token_hash", "") or "").strip()
        if not token_hash:
            raise HTTPException(status_code=401, detail="Invalid authenticated session.")
        try:
            key = bytes.fromhex(token_hash)
        except ValueError:
            key = hashlib.sha256(token_hash.encode("utf-8")).digest()
        if len(key) < 16:
            key = hashlib.sha256(key).digest()
        return key

    def issue(self, session: AuthSession, business_user_id: int) -> str:
        message = b":".join(
            [
                _REFERENCE_CONTEXT,
                str(int(session.session_id)).encode("ascii"),
                str(int(session.user_id)).encode("ascii"),
                str(int(business_user_id)).encode("ascii"),
            ]
        )
        digest = hmac.new(self._key(session), message, hashlib.sha256).digest()[:_DIGEST_BYTES]
        encoded = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
        return _REFERENCE_PREFIX + encoded

    @staticmethod
    def _looks_valid(reference: str) -> bool:
        if not isinstance(reference, str) or not reference.startswith(_REFERENCE_PREFIX):
            return False
        value = reference[len(_REFERENCE_PREFIX):]
        return len(value) == 32 and all(ch.isalnum() or ch in "-_" for ch in value)

    def list_active_memberships(self, db: Session, session: AuthSession):
        return db.execute(
            select(BusinessUser, Business)
            .join(Business, Business.business_id == BusinessUser.business_id)
            .where(
                BusinessUser.user_id == int(session.user_id),
                func.upper(BusinessUser.status) == "ACTIVE",
                func.upper(Business.status) == "ACTIVE",
            )
            .order_by(Business.name.asc())
        ).all()

    def resolve(
        self,
        db: Session,
        *,
        session: AuthSession,
        reference: str,
    ) -> ResolvedBusinessReference:
        if not self._looks_valid(reference):
            raise HTTPException(status_code=403, detail="Invalid or expired business reference.")

        # Deliberately search only memberships belonging to session.user_id.
        # A forged reference never becomes a cross-user lookup primitive.
        rows = db.execute(
            select(BusinessUser, Business)
            .join(Business, Business.business_id == BusinessUser.business_id)
            .where(BusinessUser.user_id == int(session.user_id))
            .order_by(BusinessUser.business_user_id.asc())
        ).all()

        for membership, business in rows:
            expected = self.issue(session, int(membership.business_user_id))
            if not hmac.compare_digest(expected, reference):
                continue

            if str(membership.status).upper() != "ACTIVE":
                raise HTTPException(status_code=403, detail="Business access is inactive.")
            if str(business.status).upper() != "ACTIVE":
                raise HTTPException(status_code=403, detail="Business is inactive.")

            return ResolvedBusinessReference(membership=membership, business=business)

        raise HTTPException(status_code=403, detail="Invalid or expired business reference.")


business_reference_service = BusinessReferenceService()
