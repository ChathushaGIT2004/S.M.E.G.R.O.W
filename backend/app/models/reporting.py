from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func

from app.core.base import Base


class ReportTemplate(Base):
    __tablename__ = "report_templates"

    template_id = Column(Integer, primary_key=True, index=True)
    business_id = Column(Integer, ForeignKey("businesses.business_id", ondelete="CASCADE"), nullable=False, index=True)
    created_by = Column(Integer, ForeignKey("business_users.business_user_id", ondelete="SET NULL"), nullable=True, index=True)
    name = Column(String(180), nullable=False, index=True)
    description = Column(Text, nullable=True)
    domain = Column(String(50), nullable=False, index=True)
    configuration = Column(JSONB, nullable=False, default=dict, server_default="{}")
    is_shared = Column(Boolean, nullable=False, default=False, server_default="false", index=True)
    status = Column(String(20), nullable=False, default="ACTIVE", server_default="ACTIVE", index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


@dataclass
class ReportRun:
    """Compatibility DTO for report history stored in activity_logs."""
    business_id: int
    generated_by: int | None
    report_name: str
    report_key: str
    configuration_snapshot: dict
    export_format: str = "PREVIEW"
    status: str = "SUCCESS"
    row_count: int = 0
    error_message: str | None = None
    template_id: int | None = None
    run_id: int | None = None
    generated_at: datetime | None = None

    def to_dict(self):
        return asdict(self)


__all__ = ["ReportTemplate", "ReportRun"]
