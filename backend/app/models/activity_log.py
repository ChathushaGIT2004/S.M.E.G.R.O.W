from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func
from app.core.base import Base


class ActivityLog(Base):
    __tablename__ = "activity_logs"

    log_id = Column(Integer, primary_key=True, index=True)
    business_id = Column(Integer, ForeignKey("businesses.business_id", ondelete="SET NULL"), nullable=True, index=True)
    business_user_id = Column(Integer, ForeignKey("business_users.business_user_id", ondelete="SET NULL"), nullable=True, index=True)
    action_type = Column(String(100), nullable=False, index=True)
    module_type = Column(String(100), nullable=True, index=True)
    action_description = Column(Text, nullable=True)
    entity_id = Column(Integer, nullable=True, index=True)
    entity_type = Column(String(100), nullable=True)
    old_value = Column(JSONB, nullable=True)
    new_value = Column(JSONB, nullable=True)
    action_status = Column(String(50), nullable=True, index=True)
    failure_reason = Column(Text, nullable=True)
    session_token = Column(Text, nullable=True)
    device_info = Column(JSONB, nullable=True)
    ip_address = Column(String(45), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
