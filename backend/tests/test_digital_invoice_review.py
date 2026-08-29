import asyncio
import time

import pytest
from fastapi import HTTPException
from starlette.requests import Request
from starlette.responses import Response

from app.domains.sales.documents.public_link import public_document_link_service
from app.security.middleware import SecurityMiddleware


def _request(path: str, method: str = "GET") -> Request:
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method,
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "query_string": b"",
        "headers": [],
        "client": ("127.0.0.1", 12345),
        "server": ("127.0.0.1", 8000),
    }
    return Request(scope)


def test_signed_digital_invoice_token_round_trip():
    token = public_document_link_service.create_token(document_id=123, business_id=42)
    decoded = public_document_link_service.decode_token(token)
    assert decoded.document_id == 123
    assert decoded.business_id == 42
    assert decoded.expires_at > int(time.time())


def test_tampered_digital_invoice_token_is_rejected():
    token = public_document_link_service.create_token(document_id=123, business_id=42)
    body, sig = token.split(".", 1)
    broken = f"{body}.{sig[:-1]}{'A' if sig[-1] != 'A' else 'B'}"
    with pytest.raises(HTTPException) as exc:
        public_document_link_service.decode_token(broken)
    assert exc.value.status_code == 404


def test_public_invoice_get_bypasses_login():
    middleware = SecurityMiddleware(lambda scope, receive, send: None)

    async def call_next(request):
        return Response("ok", status_code=200)

    response = asyncio.run(middleware.dispatch(_request("/public/invoices/token", "GET"), call_next))
    assert response.status_code == 200


def test_public_invoice_review_post_bypasses_login():
    middleware = SecurityMiddleware(lambda scope, receive, send: None)

    async def call_next(request):
        return Response("ok", status_code=200)

    response = asyncio.run(middleware.dispatch(_request("/public/invoices/token/review", "POST"), call_next))
    assert response.status_code == 200


def test_public_frontend_url_contains_review_capable_token():
    url = public_document_link_service.frontend_url(document_id=77, business_id=9)
    assert "digital-invoice.html?token=" in url
    assert "api=" in url


def test_digital_invoice_routes_are_registered_in_main_source():
    from pathlib import Path
    main_source = (Path(__file__).resolve().parents[1] / "app" / "main.py").read_text(encoding="utf-8")
    sales_router = (Path(__file__).resolve().parents[1] / "app" / "domains" / "sales" / "documents" / "router.py").read_text(encoding="utf-8")
    assert "public_business_invitation_router" in main_source or "public_invoice_router" in main_source
    assert '/{document_id}/digital-link' in sales_router


def test_public_payment_serializer_uses_financial_transaction_fields():
    from datetime import date
    from types import SimpleNamespace
    from app.domains.sales.public_invoice_router import _public_payment_payload

    tx = SimpleNamespace(
        transaction_id=91,
        transaction_date=date(2026, 8, 25),
        transaction_method="BANK_TRANSFER",
        transaction_amount="1250.50",
        description="REF:TXN-445\nPart payment",
        status="COMPLETED",
    )
    payload = _public_payment_payload(tx)
    assert payload["transaction_id"] == 91
    assert payload["amount"] == 1250.50
    assert payload["reference_number"] == "TXN-445"
    assert payload["notes"] == "Part payment"
    assert payload["status"] == "COMPLETED"
