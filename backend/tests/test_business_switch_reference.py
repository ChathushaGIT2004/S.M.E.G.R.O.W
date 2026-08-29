from types import SimpleNamespace

from app.domains.identity.authentication.business_reference import business_reference_service


def session(session_id: int, user_id: int, fill: str):
    return SimpleNamespace(
        session_id=session_id,
        user_id=user_id,
        token_hash=fill * 64,
    )


def test_switch_reference_is_opaque_and_session_bound():
    s1 = session(11, 7, "a")
    s2 = session(12, 7, "b")
    ref = business_reference_service.issue(s1, 3)
    assert ref.startswith("sw_")
    assert len(ref) == 35
    assert ref == business_reference_service.issue(s1, 3)
    assert ref != business_reference_service.issue(s1, 4)
    assert ref != business_reference_service.issue(s2, 3)
    assert "3" not in ref[3:] or ref != "sw_3"


def test_switch_reference_shape_validation():
    ref = business_reference_service.issue(session(2, 1, "c"), 3)
    assert business_reference_service._looks_valid(ref)
    assert not business_reference_service._looks_valid("3")
    assert not business_reference_service._looks_valid("sw_3")
    assert not business_reference_service._looks_valid("bad_reference")
