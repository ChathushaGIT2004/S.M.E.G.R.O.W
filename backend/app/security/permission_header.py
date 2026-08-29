"""SMEGROW client permission-intent header contract.

The browser may declare the permission it intends to use via the HTTP
``Permission`` header, but this value is NEVER treated as proof of authorization.
The backend must still authenticate the bearer session, resolve the server-side
permission for the route, and verify the authenticated BusinessUser has that
permission.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

from fastapi import HTTPException, Request, status

PERMISSION_HEADER = "Permission"
_PERMISSION_PATTERN = re.compile(r"^[A-Za-z0-9_.:-]{2,120}$")


@dataclass(frozen=True)
class PermissionHeaderResult:
    supplied: str
    expected: str


def normalize_permission(value: str | None) -> str:
    """Normalize a permission tag without changing its semantic key."""
    if value is None:
        return ""
    return value.strip().lower()


def read_permission_header(request: Request, *, required: bool = True) -> str:
    """Read and validate the client's permission-intent header."""
    raw = request.headers.get(PERMISSION_HEADER)
    value = normalize_permission(raw)

    if not value:
        if required:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "code": "PERMISSION_HEADER_REQUIRED",
                    "message": "Permission header is required for this protected request.",
                },
            )
        return ""

    if not _PERMISSION_PATTERN.fullmatch(value):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "INVALID_PERMISSION_HEADER",
                "message": "Permission header format is invalid.",
            },
        )

    return value


def assert_permission_header_matches(
    request: Request,
    expected_permission: str,
) -> PermissionHeaderResult:
    """Require the browser declaration to match the server-resolved permission.

    SECURITY RULE: ``expected_permission`` must come from the backend's route /
    method resolver or from a hard-coded endpoint dependency. Never derive it
    from the client's header.
    """
    supplied = read_permission_header(request)
    expected = normalize_permission(expected_permission)

    if not expected:
        raise RuntimeError("Server did not resolve a permission for protected route")

    if supplied != expected:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "PERMISSION_HEADER_MISMATCH",
                "message": "Requested permission does not match this endpoint.",
            },
        )

    return PermissionHeaderResult(supplied=supplied, expected=expected)


def optional_permission_header(request: Request) -> Optional[str]:
    value = read_permission_header(request, required=False)
    return value or None
