from datetime import date, datetime
from decimal import Decimal
from typing import Any
from pydantic import BaseModel, ConfigDict, Field, model_validator


class EmployeeRequestCreate(BaseModel):
    requested_date: date = Field(default_factory=date.today)
    request_type: str = Field(min_length=1, max_length=100)
    title: str = Field(min_length=1, max_length=255)
    description: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    requested_amount: Decimal | None = Field(default=None, ge=0)
    request_data: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_dates(self):
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError("end_date cannot be before start_date.")
        return self


class EmployeeRequestUpdate(BaseModel):
    request_type: str | None = Field(default=None, min_length=1, max_length=100)
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    requested_amount: Decimal | None = Field(default=None, ge=0)
    request_data: dict[str, Any] | None = None


class EmployeeRequestReview(BaseModel):
    review_notes: str | None = Field(default=None, max_length=1000)


class EmployeeRequestRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    request_id: int
    business_id: int
    requested_by: int
    requested_date: date
    request_type: str
    title: str
    description: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    requested_amount: Decimal | None = None
    request_data: dict[str, Any] = Field(default_factory=dict)
    status: str
    reviewed_by: int | None = None
    reviewed_date: date | None = None
    review_notes: str | None = None
    created_at: datetime
    updated_at: datetime


class EmployeeRequestListRead(BaseModel):
    items: list[EmployeeRequestRead]
    total: int
    skip: int
    limit: int
