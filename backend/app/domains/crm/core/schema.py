from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class InteractionCreate(BaseModel):
    customer_id: int
    interaction_type: str = Field(min_length=1, max_length=50)
    subject: str | None = Field(default=None, max_length=255)
    notes: str | None = None
    sales_document_id: int | None = None
    interaction_at: datetime | None = None


class InteractionUpdate(BaseModel):
    interaction_type: str | None = Field(default=None, min_length=1, max_length=50)
    subject: str | None = Field(default=None, max_length=255)
    notes: str | None = None
    sales_document_id: int | None = None
    interaction_at: datetime | None = None


class InteractionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    interaction_id: int
    business_id: int
    customer_id: int
    interaction_type: str
    subject: str | None = None
    notes: str | None = None
    sales_document_id: int | None = None
    interaction_at: datetime
    created_at: datetime
    created_by: int | None = None


class SegmentCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = None


class SegmentUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = None
    status: str | None = Field(default=None, max_length=30)


class SegmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    segment_id: int
    business_id: int
    name: str
    description: str | None = None
    status: str
    created_at: datetime
    updated_at: datetime


class SegmentMemberCreate(BaseModel):
    customer_id: int
