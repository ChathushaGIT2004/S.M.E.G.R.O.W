from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from urllib.parse import quote

from fastapi import HTTPException

from app.core.config import settings


def _b64e(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64d(data: str) -> bytes:
    padding = "=" * ((4 - len(data) % 4) % 4)
    return base64.urlsafe_b64decode((data + padding).encode("ascii"))


@dataclass(frozen=True)
class PublicDocumentToken:
    document_id: int
    business_id: int
    expires_at: int


class PublicDocumentLinkService:
    purpose = "digital_sales_document_v1"

    def _secret(self) -> bytes:
        return str(settings.SECRET_KEY).encode("utf-8")

    def create_token(self, *, document_id: int, business_id: int) -> str:
        ttl_days = max(1, int(getattr(settings, "PUBLIC_INVOICE_LINK_DAYS", 120)))
        payload = {
            "p": self.purpose,
            "d": int(document_id),
            "b": int(business_id),
            "exp": int(time.time()) + ttl_days * 86400,
        }
        raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
        body = _b64e(raw)
        signature = _b64e(hmac.new(self._secret(), body.encode("ascii"), hashlib.sha256).digest())
        return f"{body}.{signature}"

    def decode_token(self, token: str) -> PublicDocumentToken:
        try:
            body, signature = token.split(".", 1)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail="Digital invoice link is invalid.") from exc

        expected = _b64e(hmac.new(self._secret(), body.encode("ascii"), hashlib.sha256).digest())
        if not hmac.compare_digest(signature, expected):
            raise HTTPException(status_code=404, detail="Digital invoice link is invalid.")

        try:
            payload = json.loads(_b64d(body).decode("utf-8"))
            if payload.get("p") != self.purpose:
                raise ValueError("purpose")
            result = PublicDocumentToken(
                document_id=int(payload["d"]),
                business_id=int(payload["b"]),
                expires_at=int(payload["exp"]),
            )
        except Exception as exc:
            raise HTTPException(status_code=404, detail="Digital invoice link is invalid.") from exc

        if result.expires_at < int(time.time()):
            raise HTTPException(status_code=410, detail="This digital invoice link has expired.")
        return result

    def frontend_url(self, *, document_id: int, business_id: int) -> str:
        token = self.create_token(document_id=document_id, business_id=business_id)
        public_app = str(getattr(settings, "PUBLIC_APP_URL", "http://127.0.0.1:5500")).rstrip("/")
        public_api = str(getattr(settings, "PUBLIC_API_URL", "http://127.0.0.1:8000")).rstrip("/")
        return f"{public_app}/digital-invoice.html?token={quote(token)}&api={quote(public_api)}"


public_document_link_service = PublicDocumentLinkService()
