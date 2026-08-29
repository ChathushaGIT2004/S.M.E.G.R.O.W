from sqlalchemy import Column, Integer, String, Text, Date, DateTime, Numeric, Boolean, ForeignKey
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func
from app.core.base import Base


class AIInsight(Base):
    __tablename__ = "ai_insights"

    prediction_id = Column(Integer, primary_key=True, index=True)
    business_id = Column(Integer, ForeignKey("businesses.business_id", ondelete="CASCADE"), nullable=False, index=True)
    requested_by = Column(Integer, ForeignKey("business_users.business_user_id", ondelete="SET NULL"), nullable=True)
    prediction_type = Column(String(100), nullable=False)
    module_type = Column(String(100), nullable=True)
    entity_type = Column(String(100), nullable=True)
    entity_id = Column(Integer, nullable=True)
    title = Column(String(255), nullable=True)
    description = Column(Text, nullable=True)
    prediction_date = Column(Date, nullable=False)
    period_start = Column(Date, nullable=True)
    period_end = Column(Date, nullable=True)
    forecast_period = Column(String(50), nullable=True)
    predicted_value = Column(Numeric(18, 4), nullable=True)
    predicted_unit = Column(String(50), nullable=True)
    input_data = Column(JSONB, nullable=True)
    prediction_result = Column(JSONB, nullable=False)
    explanation = Column(JSONB, nullable=True)
    recommendations = Column(JSONB, nullable=True)
    confidence_score = Column(Numeric(6, 5), nullable=True)
    risk_level = Column(String(30), nullable=True)
    model_name = Column(String(150), nullable=True)
    model_version = Column(String(50), nullable=True)
    algorithm = Column(String(100), nullable=True)
    model_metrics = Column(JSONB, nullable=True)
    status = Column(String(50), default="completed", nullable=False)
    failure_reason = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    generated_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
