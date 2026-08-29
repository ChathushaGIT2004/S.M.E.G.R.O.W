from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.sql import func
from sqlalchemy.dialects.postgresql import JSONB
from app.core.base import Base


class Customer(Base):
    __tablename__ = "customers"

    customer_id = Column(Integer, primary_key=True, index=True)
    business_id = Column(Integer, ForeignKey("businesses.business_id", ondelete="CASCADE"), nullable=False, index=True)
    customer_name = Column(String(255), nullable=False, index=True)
    contact_number = Column(String(30), nullable=True)
    address = Column(Text, nullable=True)
    email = Column(String(255), nullable=True, index=True)
    status = Column(String(30), default="ACTIVE", nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    created_by = Column(Integer, ForeignKey("business_users.business_user_id", ondelete="SET NULL"), nullable=True, index=True)
    updated_by = Column(Integer, ForeignKey("business_users.business_user_id", ondelete="SET NULL"), nullable=True, index=True)


class CustomerInteraction(Base):
    __tablename__ = "customer_interactions"

    interaction_id = Column(Integer, primary_key=True, index=True)
    business_id = Column(Integer, ForeignKey("businesses.business_id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id = Column(Integer, ForeignKey("customers.customer_id", ondelete="CASCADE"), nullable=True, index=True)
    interaction_type = Column(String(50), nullable=False, index=True)
    subject = Column(String(255), nullable=True)
    notes = Column(Text, nullable=True)
    interaction_data = Column(JSONB, nullable=False, default=dict, server_default="{}")
    sales_document_id = Column(Integer, ForeignKey("sales_documents.document_id", ondelete="SET NULL"), nullable=True, index=True)
    interaction_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    created_by = Column(Integer, ForeignKey("business_users.business_user_id", ondelete="SET NULL"), nullable=True)


class CustomerSegment(Base):
    __tablename__ = "customer_segments"

    segment_id = Column(Integer, primary_key=True, index=True)
    business_id = Column(Integer, ForeignKey("businesses.business_id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(120), nullable=False, index=True)
    description = Column(Text, nullable=True)
    status = Column(String(30), default="ACTIVE", nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    created_by = Column(Integer, ForeignKey("business_users.business_user_id", ondelete="SET NULL"), nullable=True)
    updated_by = Column(Integer, ForeignKey("business_users.business_user_id", ondelete="SET NULL"), nullable=True)


class CustomerSegmentMember(Base):
    __tablename__ = "customer_segment_members"

    membership_id = Column(Integer, primary_key=True, index=True)
    business_id = Column(Integer, ForeignKey("businesses.business_id", ondelete="CASCADE"), nullable=False, index=True)
    segment_id = Column(Integer, ForeignKey("customer_segments.segment_id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id = Column(Integer, ForeignKey("customers.customer_id", ondelete="CASCADE"), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    created_by = Column(Integer, ForeignKey("business_users.business_user_id", ondelete="SET NULL"), nullable=True)
