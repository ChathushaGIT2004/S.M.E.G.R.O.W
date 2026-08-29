from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func

from app.core.base import Base


class AIModelRun(Base):
    __tablename__ = "ai_model_runs"

    run_id = Column(Integer, primary_key=True, index=True)
    business_id = Column(
        Integer,
        ForeignKey("businesses.business_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    prediction_type = Column(String(100), nullable=False, index=True)
    domain = Column(String(50), nullable=True, index=True)
    run_type = Column(String(40), nullable=False, index=True)
    request_id = Column(String(36), nullable=True, index=True)
    triggered_by = Column(
        Integer,
        ForeignKey("business_users.business_user_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    insight_id = Column(
        Integer,
        ForeignKey("ai_insights.prediction_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    status = Column(String(30), nullable=False, default="QUEUED", index=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    duration_ms = Column(Integer, nullable=True)
    model_name = Column(String(150), nullable=True)
    model_version = Column(String(50), nullable=True)
    error_message = Column(Text, nullable=True)
    run_metadata = Column(JSONB, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
