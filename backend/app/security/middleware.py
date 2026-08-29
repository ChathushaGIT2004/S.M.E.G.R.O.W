from fastapi import HTTPException, Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.core.database import SessionLocal
from app.security.context import SecurityContext
from app.security.manager import security_manager
from app.security.path_resolver import resolve_module


class SecurityMiddleware(BaseHTTPMiddleware):

    async def dispatch(
        self,
        request: Request,
        call_next,
    ):

        if request.method == "OPTIONS":
            return await call_next(request)

        # Business logos and product images are display assets. Browser <img>
        # requests do not carry the API bearer token, so GET/HEAD media reads
        # must bypass API authentication. All media mutations remain protected
        # because upload/delete/set-primary operations live under /api routes.
        if (
            request.method in {"GET", "HEAD"}
            and request.url.path.startswith("/media/")
        ):
            return await call_next(request)

        # Signed digital-invoice links are intentionally customer-facing.
        # The opaque HMAC token is the authorization boundary for viewing the
        # invoice and submitting its one allowed review.
        if (
            request.method in {"GET", "POST", "HEAD"}
            and request.url.path.startswith("/public/invoices/")
        ):
            return await call_next(request)

        # Business type catalog is public read-only registration metadata.
        # It contains no business/user data and is used before a business
        # workspace exists, so authentication must not be required.
        if (
            request.method in {"GET", "HEAD"}
            and (
                request.url.path == "/public/business-types"
                or request.url.path.startswith("/public/business-types/")
            )
        ):
            return await call_next(request)

        # Business invitation links are public by design. The high-entropy
        # one-time token is the authorization boundary; only preview/accept are
        # exposed under this public prefix.
        if (
            request.method in {"GET", "POST", "HEAD"}
            and request.url.path.startswith("/public/business-invitations/")
        ):
            return await call_next(request)

        if request.url.path in {
            "/docs",
            "/redoc",
            "/openapi.json",
        } or request.url.path.startswith("/internal/ml-data/"):
            # Internal ML data routes use their own X-ML-Service-Key check.
            return await call_next(request)

        security_db = SessionLocal()

        try:
            context = SecurityContext(
                request=request,
                db=security_db,
                method=request.method.upper(),
                path=request.url.path,
                module=resolve_module(
                    request.url.path
                ),
            )

            try:
                context = security_manager.check(
                    context
                )

                # validate_session updates last_seen_at.
                # Commit BEFORE route opens another DB session.
                security_db.commit()

            except HTTPException as exc:
                security_db.rollback()

                return JSONResponse(
                    status_code=exc.status_code,
                    content={
                        "success": False,
                        "message": str(exc.detail),
                        "data": None,
                        "error": "security_error",
                    },
                )

            request.state.security = context
            request.state.session = context.session
            request.state.business_user = (
                context.business_user
            )

        finally:
            security_db.close()

        return await call_next(request)
