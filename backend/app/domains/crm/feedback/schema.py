from datetime import date
from pydantic import BaseModel, ConfigDict, Field

class FeedbackCreate(BaseModel):
    sales_document_id: int
    rating: int = Field(ge=1, le=5)
    comment: str | None = None
    submitted_date: date = Field(default_factory=date.today)

class FeedbackUpdate(BaseModel):
    rating: int | None = Field(default=None, ge=1, le=5)
    comment: str | None = None
    submitted_date: date | None = None

class FeedbackRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    feedback_id: int
    sales_document_id: int
    rating: int
    comment: str | None = None
    submitted_date: date

class FeedbackListRead(BaseModel):
    items: list[FeedbackRead]
    total: int
    skip: int
    limit: int
