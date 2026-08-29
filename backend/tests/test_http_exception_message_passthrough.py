from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from app.core.exception_handlers import register_exception_handlers


def _client() -> TestClient:
    app = FastAPI()
    register_exception_handlers(app)

    @app.get("/conflict")
    def conflict():
        raise HTTPException(
            status_code=409,
            detail="An account already exists with this email address. Sign in instead or use another email.",
        )

    @app.get("/structured-error")
    def structured_error():
        raise HTTPException(status_code=400, detail={"field": "email", "reason": "invalid"})

    return TestClient(app)


def test_string_http_exception_detail_is_returned_as_message():
    response = _client().get("/conflict")

    assert response.status_code == 409
    assert response.json() == {
        "success": False,
        "message": "An account already exists with this email address. Sign in instead or use another email.",
        "data": None,
        "error": "An account already exists with this email address. Sign in instead or use another email.",
    }


def test_non_string_http_exception_detail_keeps_generic_message():
    response = _client().get("/structured-error")

    assert response.status_code == 400
    assert response.json() == {
        "success": False,
        "message": "Request failed",
        "data": None,
        "error": {"field": "email", "reason": "invalid"},
    }
