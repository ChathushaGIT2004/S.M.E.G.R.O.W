from app.domains.identity.authentication.schema import (
    BusinessRoleSummary,
    BusinessSelectRequest,
    BusinessSessionRead,
    BusinessSwitchOptionRead,
    SwitchBusinessRequest,
)
from app.security.schema import SessionRead


def test_login_business_role_exposes_only_opaque_switch_reference():
    fields = set(BusinessRoleSummary.model_fields)
    assert "switch_ref" in fields
    assert "business_user_id" not in fields
    assert "business_id" not in fields
    assert "user_id" not in fields


def test_business_selection_accepts_only_switch_ref():
    fields = set(BusinessSelectRequest.model_fields)
    assert fields == {"switch_ref"}


def test_switch_request_accepts_only_switch_ref():
    fields = set(SwitchBusinessRequest.model_fields)
    assert fields == {"switch_ref"}


def test_switch_options_do_not_expose_internal_ids():
    fields = set(BusinessSwitchOptionRead.model_fields)
    assert "switch_ref" in fields
    assert "business_user_id" not in fields
    assert "business_id" not in fields
    assert "user_id" not in fields


def test_business_session_response_does_not_expose_internal_ids():
    fields = set(BusinessSessionRead.model_fields)
    assert "business_user_id" not in fields
    assert "business_id" not in fields
    assert "user_id" not in fields


def test_security_session_status_does_not_expose_internal_ids():
    fields = set(SessionRead.model_fields)
    assert "session_id" not in fields
    assert "user_id" not in fields
    assert "selected_business_user_id" not in fields
