from sqlalchemy import Column, Integer, Text, Boolean, DateTime, ForeignKey
from sqlalchemy.sql import func

from app.core.base import Base


class AuthCredential(Base):
    __tablename__ = "auth_credentials"

    credential_id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    user_id = Column(
        Integer,
        ForeignKey(
            "users.user_id",
            ondelete="CASCADE"
        ),
        nullable=False,
        index=True
    )

    password_hash = Column(
        Text,
        nullable=False
    )

    password_salt = Column(
        Text,
        nullable=True
    )

    is_primary = Column(
        Boolean,
        default=True,
        nullable=False
    )

    is_verified = Column(
        Boolean,
        default=False,
        nullable=False
    )

    last_login = Column(
        DateTime(timezone=True),
        nullable=True
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )

    failed_login_attempt = Column(
        Integer,
        default=0,
        nullable=False
    )

    locked_until = Column(
        DateTime(timezone=True),
        nullable=True
    )