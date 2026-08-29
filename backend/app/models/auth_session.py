from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func

from app.core.base import Base


class AuthSession(Base):
    __tablename__ = "auth_sessions"

    session_id = Column(
        Integer,
        primary_key=True,
        index=True,
    )

    user_id = Column(
        Integer,
        ForeignKey(
            "users.user_id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    # NULL only while the user is in a temporary authenticated state.
    selected_business_user_id = Column(
        Integer,
        ForeignKey(
            "business_users.business_user_id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )

    token_hash = Column(
        Text,
        unique=True,
        nullable=False,
        index=True,
    )

    # PASSWORD / EMAIL_OTP
    login_method = Column(
        String(30),
        nullable=False,
    )

    # TEMPORARY / BUSINESS / SYSTEM_ADMIN
    session_type = Column(
        String(30),
        default="TEMPORARY",
        nullable=False,
        index=True,
    )

    is_temporary = Column(
        Boolean,
        default=True,
        nullable=False,
    )

    # CREATE_BUSINESS / SELECT_BUSINESS / None
    temporary_reason = Column(
        String(50),
        nullable=True,
    )

    is_active = Column(
        Boolean,
        default=True,
        nullable=False,
        index=True,
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    expires_at = Column(
        DateTime(timezone=True),
        nullable=False,
    )

    last_seen_at = Column(
        DateTime(timezone=True),
        nullable=True,
    )

    logged_out_at = Column(
        DateTime(timezone=True),
        nullable=True,
    )

    revoked_reason = Column(
        String(255),
        nullable=True,
    )

    ip_address = Column(
        String(45),
        nullable=True,
    )

    device_info = Column(
        JSONB,
        nullable=True,
    )

    # PostgreSQL: at most one active session for each user.
    __table_args__ = (
        Index(
            "uq_auth_sessions_one_active_per_user",
            "user_id",
            unique=True,
            postgresql_where=text("is_active = TRUE"),
        ),
    )
