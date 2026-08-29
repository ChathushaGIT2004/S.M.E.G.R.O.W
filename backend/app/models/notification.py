from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.sql import func
from app.core.base import Base


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        UniqueConstraint("business_id", "notification_type", "entity_type", "entity_id", "status", name="uq_notification_open_entity"),
    )

    notification_id = Column(Integer, primary_key=True, index=True)
    business_id = Column(Integer, ForeignKey("businesses.business_id", ondelete="CASCADE"), nullable=False, index=True)
    business_user_id = Column(Integer, ForeignKey("business_users.business_user_id", ondelete="CASCADE"), nullable=True, index=True)
    notification_type = Column(String(60), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    message = Column(Text, nullable=False)
    severity = Column(String(20), default="INFO", nullable=False, index=True)
    entity_type = Column(String(60), nullable=True, index=True)
    entity_id = Column(Integer, nullable=True, index=True)
    is_read = Column(Boolean, default=False, nullable=False, index=True)
    status = Column(String(20), default="OPEN", nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    read_at = Column(DateTime(timezone=True), nullable=True)
