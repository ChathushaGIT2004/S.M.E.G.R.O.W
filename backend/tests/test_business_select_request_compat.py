from pydantic import ValidationError

from app.domains.identity.authentication.schema import BusinessSelectRequest


def test_select_business_accepts_opaque_switch_ref():
    ref = "sw_" + "A" * 32
    payload = BusinessSelectRequest.model_validate({"switch_ref": ref})
    assert payload.switch_ref == ref
    assert payload.business_user_id is None


def test_select_business_accepts_camel_case_switch_ref():
    ref = "sw_" + "B" * 32
    payload = BusinessSelectRequest.model_validate({"switchRef": ref})
    assert payload.switch_ref == ref


def test_select_business_accepts_legacy_business_user_id():
    payload = BusinessSelectRequest.model_validate({"business_user_id": 17})
    assert payload.business_user_id == 17
    assert payload.switch_ref is None


def test_select_business_accepts_legacy_camel_case_business_user_id():
    payload = BusinessSelectRequest.model_validate({"businessUserId": 17})
    assert payload.business_user_id == 17


def test_select_business_accepts_legacy_business_id():
    payload = BusinessSelectRequest.model_validate({"business_id": 8})
    assert payload.business_id == 8


def test_select_business_accepts_legacy_camel_case_business_id():
    payload = BusinessSelectRequest.model_validate({"businessId": 8})
    assert payload.business_id == 8


def test_select_business_rejects_empty_selection():
    try:
        BusinessSelectRequest.model_validate({})
    except ValidationError as exc:
        assert "Provide switch_ref" in str(exc)
    else:
        raise AssertionError("empty business selection should fail validation")
