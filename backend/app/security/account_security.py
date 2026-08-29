from fastapi import HTTPException

from app.models.user import User
from app.security.context import SecurityContext
from app.security.feature import SecurityFeature


class AccountSecurity(SecurityFeature):

    def __init__(self):
        super().__init__(
            "account",
            True,
        )


    def should_check(
        self,
        context: SecurityContext,
    ) -> bool:
        return (
            not context.is_public
            and context.session is not None
        )


    def check(
        self,
        context: SecurityContext,
    ) -> None:

        user = context.db.get(
            User,
            context.session.user_id,
        )

        if user is None:
            raise HTTPException(
                status_code=401,
                detail="Session user no longer exists.",
            )

        if str(user.status).upper() != "ACTIVE":
            raise HTTPException(
                status_code=403,
                detail="User account is inactive.",
            )

        context.metadata["user"] = user


account_security = AccountSecurity()
