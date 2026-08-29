from sqlalchemy import Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func

from app.core.base import Base


class BusinessInvitation(Base):
    __tablename__ = "business_invitations"

    invitation_id = Column(Integer, primary_key=True, index=True)
    business_id = Column(
        Integer,
        ForeignKey("businesses.business_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id = Column(Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True, index=True)
    business_user_id = Column(
        Integer,
        ForeignKey("business_users.business_user_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    invited_by = Column(
        Integer,
        ForeignKey("business_users.business_user_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    name = Column(String(200), nullable=False)
    email = Column(String(320), nullable=False, index=True)
    phone = Column(String(60), nullable=True)
    role = Column(String(30), nullable=False, index=True)
    permission_profile = Column(String(60), nullable=True)
    permission_overrides = Column(JSONB, nullable=False, default=dict, server_default="{}")
    member_data = Column(JSONB, nullable=False, default=dict, server_default="{}")

    # Only a SHA-256 digest is stored. The raw invitation token exists only in
    # the email/link returned at creation/resend time.
    token_hash = Column(String(64), nullable=False, unique=True, index=True)
    status = Column(String(30), nullable=False, default="PENDING", server_default="PENDING", index=True)
    expires_at = Column(DateTime(timezone=True), nullable=False, index=True)
    accepted_at = Column(DateTime(timezone=True), nullable=True)
    cancelled_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
