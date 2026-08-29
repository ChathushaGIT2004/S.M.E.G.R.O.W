from pathlib import Path


def _read(rel: str) -> str:
    root = Path(__file__).resolve().parents[1]
    return (root / rel).read_text(encoding="utf-8")


def test_business_creation_accepts_both_temporary_reasons():
    source = _read("app/security/session_security.py")
    assert "def require_business_creation_session" in source
    assert '"CREATE_BUSINESS"' in source
    assert '"SELECT_BUSINESS"' in source


def test_business_security_uses_business_creation_guard():
    source = _read("app/security/business_security.py")
    assert "require_business_creation_session" in source
    assert 'reason="CREATE_BUSINESS"' not in source


def test_business_service_uses_business_creation_guard():
    source = _read("app/domains/business/businesses/service.py")
    assert "require_business_creation_session" in source


def test_frontend_create_business_uses_current_temporary_token_and_new_session():
    source = _read("../frontend 2/public/legacy/js/auth.js")
    assert 'token:temporarySession' in source
    assert 'session_token' in source
    assert 'openingFinancialSetup' in source


def test_guard_runtime_accepts_select_business_temporary_session():
    from types import SimpleNamespace
    from app.security.session_security import session_security

    session = SimpleNamespace(
        session_type="TEMPORARY",
        is_temporary=True,
        is_active=True,
        temporary_reason="SELECT_BUSINESS",
    )
    session_security.require_business_creation_session(session)


def test_guard_runtime_rejects_unrelated_temporary_reason():
    from types import SimpleNamespace
    from fastapi import HTTPException
    from app.security.session_security import session_security

    session = SimpleNamespace(
        session_type="TEMPORARY",
        is_temporary=True,
        is_active=True,
        temporary_reason="PASSWORD_RESET",
    )
    try:
        session_security.require_business_creation_session(session)
    except HTTPException as exc:
        assert exc.status_code == 403
        assert "does not permit business creation" in str(exc.detail)
    else:
        raise AssertionError("Unrelated temporary reason was accepted")
