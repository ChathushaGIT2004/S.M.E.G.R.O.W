from sqlalchemy import Boolean, Column, Date, DateTime, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func

from app.core.base import Base


class BusinessUser(Base):
    __tablename__ = "business_users"

    business_user_id = Column(Integer, primary_key=True, index=True)
    user_id = Column(
        Integer,
        ForeignKey("users.user_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    business_id = Column(
        Integer,
        ForeignKey("businesses.business_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # SMEGROW predefined business roles for all newly managed memberships.
    # Existing legacy role rows may remain readable during migration.
    role = Column(String(30), nullable=False, index=True)

    # One OWNER per business is designated as the primary ownership holder.
    # Additional OWNER memberships may exist, but only the primary owner can
    # transfer primary ownership or administer other OWNER memberships.
    is_primary_owner = Column(Boolean, nullable=False, default=False, server_default="false", index=True)

    # Membership/invitation lifecycle. These fields preserve audit history
    # instead of deleting a person when access is suspended or removed.
    invited_by = Column(
        Integer,
        ForeignKey("business_users.business_user_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    invited_at = Column(DateTime(timezone=True), nullable=True)
    accepted_at = Column(DateTime(timezone=True), nullable=True)

    # Role-aware first-time onboarding is tracked per business membership so
    # the same user can receive the appropriate guide in each workspace.
    onboarding_completed = Column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
        index=True,
    )
    onboarding_completed_at = Column(DateTime(timezone=True), nullable=True)
    onboarding_version = Column(
        String(20),
        nullable=False,
        default="1",
        server_default="1",
    )

    # EMPLOYEE-only classifications. OWNER/PARTNER normally keep these NULL.
    employment_type = Column(String(30), nullable=True, index=True)
    permission_profile = Column(String(40), nullable=True, index=True)

    # Current role-specific configuration. For EMPLOYEE this contains the
    # employment, salary, overtime, allowance and working-time configuration.
    role_data = Column(JSONB, nullable=False, default=dict, server_default="{}")

    # Permission differences from the selected predefined permission profile.
    # Example: {"INVENTORIES_UPDATE": true, "SALES_DOCUMENTS_DELETE": false}
    permission_overrides = Column(
        JSONB,
        nullable=False,
        default=dict,
        server_default="{}",
    )

    joined_date = Column(Date, nullable=True)
    resigned_date = Column(Date, nullable=True)
    status = Column(String(30), default="ACTIVE", server_default="ACTIVE", nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
