from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.auth_session import AuthSession
from app.models.business_user import BusinessUser


class SecurityRepository:

    def get_session_by_hash(
        self,
        db: Session,
        token_hash: str,
    ) -> AuthSession | None:
        return db.scalar(
            select(AuthSession).where(
                AuthSession.token_hash == token_hash
            )
        )


    def get_business_user(
        self,
        db: Session,
        business_user_id: int,
    ) -> BusinessUser | None:
        return db.get(
            BusinessUser,
            business_user_id,
        )


repository = SecurityRepository()
