from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.activity_log import ActivityLog
from app.models.business_invitation import BusinessInvitation
from app.models.business_user import BusinessUser
from app.models.user import User


class BusinessAdminRepository:
    def actor(self, db: Session, *, business_id: int, business_user_id: int) -> BusinessUser | None:
        return db.scalar(select(BusinessUser).where(BusinessUser.business_id == business_id, BusinessUser.business_user_id == business_user_id))

    def user_by_email(self, db: Session, email: str) -> User | None:
        return db.scalar(select(User).where(func.lower(User.email) == email.lower()))

    def user(self, db: Session, user_id: int) -> User | None:
        return db.get(User, user_id)

    def membership_for_user(self, db: Session, *, business_id: int, user_id: int) -> BusinessUser | None:
        return db.scalar(select(BusinessUser).where(BusinessUser.business_id == business_id, BusinessUser.user_id == user_id))

    def member(self, db: Session, *, business_id: int, business_user_id: int) -> BusinessUser | None:
        return db.scalar(select(BusinessUser).where(BusinessUser.business_id == business_id, BusinessUser.business_user_id == business_user_id))

    def list_members(self, db: Session, *, business_id: int, search: str | None = None, role: str | None = None, status: str | None = None) -> list[tuple[BusinessUser, User]]:
        stmt = select(BusinessUser, User).join(User, User.user_id == BusinessUser.user_id).where(BusinessUser.business_id == business_id)
        if role:
            stmt = stmt.where(func.upper(BusinessUser.role) == role.upper())
        if status:
            stmt = stmt.where(func.upper(BusinessUser.status) == status.upper())
        if search:
            q = f"%{search.strip().lower()}%"
            stmt = stmt.where(func.lower(User.name).like(q) | func.lower(User.email).like(q))
        stmt = stmt.order_by(BusinessUser.is_primary_owner.desc(), BusinessUser.role, User.name)
        return list(db.execute(stmt).all())

    def invitation_by_hash(self, db: Session, token_hash: str) -> BusinessInvitation | None:
        return db.scalar(select(BusinessInvitation).where(BusinessInvitation.token_hash == token_hash))

    def invitation(self, db: Session, *, business_id: int, invitation_id: int) -> BusinessInvitation | None:
        return db.scalar(select(BusinessInvitation).where(BusinessInvitation.business_id == business_id, BusinessInvitation.invitation_id == invitation_id))

    def pending_for_email(self, db: Session, *, business_id: int, email: str) -> BusinessInvitation | None:
        return db.scalar(select(BusinessInvitation).where(
            BusinessInvitation.business_id == business_id,
            func.lower(BusinessInvitation.email) == email.lower(),
            BusinessInvitation.status == "PENDING",
        ))

    def list_invitations(self, db: Session, *, business_id: int) -> list[BusinessInvitation]:
        return list(db.scalars(select(BusinessInvitation).where(BusinessInvitation.business_id == business_id).order_by(BusinessInvitation.invitation_id.desc())).all())

    def pending_invitation_for_member(self, db: Session, *, business_id: int, business_user_id: int) -> BusinessInvitation | None:
        return db.scalar(select(BusinessInvitation).where(
            BusinessInvitation.business_id == business_id,
            BusinessInvitation.business_user_id == business_user_id,
            BusinessInvitation.status == "PENDING",
        ))

    def admin_activity(self, db: Session, *, business_id: int, limit: int = 100) -> list[tuple[ActivityLog, str | None]]:
        actor_bu = BusinessUser
        stmt = (
            select(ActivityLog, User.name)
            .outerjoin(actor_bu, actor_bu.business_user_id == ActivityLog.business_user_id)
            .outerjoin(User, User.user_id == actor_bu.user_id)
            .where(ActivityLog.business_id == business_id, ActivityLog.module_type.in_(["BUSINESS_ADMIN", "HR"]))
            .order_by(ActivityLog.log_id.desc())
            .limit(limit)
        )
        return list(db.execute(stmt).all())


repository = BusinessAdminRepository()
