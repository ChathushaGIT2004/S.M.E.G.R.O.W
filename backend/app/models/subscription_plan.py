from sqlalchemy import Column, Integer, String, Text, DateTime
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func
from app.core.base import Base


class SubscriptionPlan(Base):
    __tablename__ = "subscription_plans"

    plan_id = Column(Integer, primary_key=True, index=True)
    plan_name = Column(String(150), nullable=False)
    plan_description = Column(Text, nullable=True)
    planfeatures = Column(JSONB, nullable=True)
    planpricing = Column(JSONB, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
