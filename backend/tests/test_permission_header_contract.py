from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.security.permission_header import (
    assert_permission_header_matches,
    normalize_permission,
    read_permission_header,
)


class DummyHeaders(dict):
    def get(self, key, default=None):
        for existing_key, value in self.items():
            if existing_key.lower() == key.lower():
                return value
        return default


def request_with(**headers):
    return SimpleNamespace(headers=DummyHeaders(headers))


def test_normalize_permission():
    assert normalize_permission("  SALES.VIEW ") == "sales.view"


def test_permission_header_is_case_insensitive():
    req = request_with(permission="sales.view")
    assert read_permission_header(req) == "sales.view"


def test_missing_permission_header_is_rejected():
    with pytest.raises(HTTPException) as exc:
        read_permission_header(request_with())
    assert exc.value.status_code == 400


def test_header_must_match_server_expected_permission():
    req = request_with(Permission="sales.view")
    result = assert_permission_header_matches(req, "sales.view")
    assert result.expected == "sales.view"


def test_attacker_cannot_claim_another_permission_for_endpoint():
    req = request_with(Permission="system_admin.manage")
    with pytest.raises(HTTPException) as exc:
        assert_permission_header_matches(req, "sales.view")
    assert exc.value.status_code == 403
