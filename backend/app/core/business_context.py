from fastapi import HTTPException, Request


def business_context(request: Request) -> tuple[int, int, str]:
    business_user = getattr(request.state, "business_user", None)
    if business_user is None:
        raise HTTPException(status_code=403, detail="Active business context required.")
    return (
        business_user.business_id,
        business_user.business_user_id,
        str(business_user.role).upper(),
    )


def request_meta(request: Request) -> tuple[str | None, dict]:
    ip_address = request.client.host if request.client else None
    return ip_address, {"user_agent": request.headers.get("user-agent")}
