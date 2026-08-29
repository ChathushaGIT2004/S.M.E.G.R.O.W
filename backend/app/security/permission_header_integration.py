"""Integration pattern for SMEGROW SecurityMiddleware.

This is intentionally isolated so it can be merged into the existing security
pipeline without replacing SMEGROW's session/business/role/subscription logic.
"""

from __future__ import annotations

from fastapi import Request

from app.security.permission_header import assert_permission_header_matches


def validate_client_permission_intent(
    request: Request,
    *,
    expected_permission: str | None,
    is_public: bool,
) -> str | None:
    """Validate the Permission header after the route permission is resolved."""
    if is_public or not expected_permission:
        return None

    result = assert_permission_header_matches(request, expected_permission)
    return result.expected
