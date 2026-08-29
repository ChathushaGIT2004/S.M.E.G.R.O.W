from sqlalchemy import Column, Date, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func

from app.core.base import Base


class EmployeeRequest(Base):
    __tablename__ = "request_logs"

    request_id = Column(Integer, primary_key=True, index=True)
    business_id = Column(
        Integer,
        ForeignKey("businesses.business_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    requested_by = Column(
        Integer,
        ForeignKey("business_users.business_user_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    requested_date = Column(Date, nullable=False)
    request_type = Column(String(100), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    start_date = Column(Date, nullable=True)
    end_date = Column(Date, nullable=True)
    requested_amount = Column(Numeric(12, 2), nullable=True)

    # Flexible request-specific payload without creating a table per request type.
    # Examples:
    # OVERTIME -> {"hours": 3.5, "work_date": "2026-08-22"}
    # LEAVE -> {"leave_type": "ANNUAL", "days": 2}
    request_data = Column(JSONB, nullable=False, default=dict, server_default="{}")

    status = Column(String(30), default="PENDING", server_default="PENDING", nullable=False, index=True)
    reviewed_by = Column(
        Integer,
        ForeignKey("business_users.business_user_id", ondelete="SET NULL"),
        nullable=True,
    )
    reviewed_date = Column(Date, nullable=True)
    review_notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
