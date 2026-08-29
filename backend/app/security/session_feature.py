from fastapi import HTTPException

from app.security.context import SecurityContext
from app.security.feature import SecurityFeature
from app.security.session_security import session_security


class SessionFeature(SecurityFeature):

    def __init__(self):
        super().__init__(
            "session",
            True,
        )


    def should_check(
        self,
        context: SecurityContext,
    ) -> bool:
        return not context.is_public


    def check(
        self,
        context: SecurityContext,
    ) -> None:

        authorization = (
            context.request.headers.get(
                "Authorization"
            )
        )

        if not authorization:
            raise HTTPException(
                status_code=401,
                detail="Authentication required.",
            )

        scheme, _, token = (
            authorization.partition(" ")
        )

        if (
            scheme.lower() != "bearer"
            or not token
        ):
            raise HTTPException(
                status_code=401,
                detail=(
                    "Use Authorization: "
                    "Bearer <session_token>."
                ),
            )

        context.session = (
            session_security.validate_session(
                context.db,
                token,
            )
        )


session_feature = SessionFeature()
