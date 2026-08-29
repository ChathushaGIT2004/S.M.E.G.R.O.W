from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.auth_credential import AuthCredential
from app.models.otp_verification import OTPVerification
from app.models.user import User


class AuthenticationRepository:

    def get_user_by_id(
        self,
        db: Session,
        user_id: int,
    ) -> User | None:
        return db.get(User, user_id)


    def get_user_by_email(
        self,
        db: Session,
        email: str,
    ) -> User | None:
        return db.scalar(
            select(User).where(
                User.email == email
            )
        )


    def get_credential_by_id(
        self,
        db: Session,
        credential_id: int,
    ) -> AuthCredential | None:
        return db.get(
            AuthCredential,
            credential_id,
        )


    def get_primary_password_credential(
        self,
        db: Session,
        user_id: int,
    ) -> AuthCredential | None:
        return db.scalar(
            select(AuthCredential)
            .where(
                AuthCredential.user_id == user_id
            )
            .order_by(
                AuthCredential.is_primary.desc(),
                AuthCredential.credential_id.asc(),
            )
        )


    def get_latest_otp(
        self,
        db: Session,
        user_id: int,
        verification_type: str,
    ) -> OTPVerification | None:
        return db.scalar(
            select(OTPVerification)
            .where(
                OTPVerification.user_id == user_id,
                OTPVerification.verification_type == verification_type,
                OTPVerification.is_used.is_(False),
            )
            .order_by(
                OTPVerification.otp_id.desc()
            )
        )


repository = AuthenticationRepository()
