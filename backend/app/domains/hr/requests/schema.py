from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field, model_validator

from app.domains.hr.constants import REQUEST_TYPES
from app.domains.hr.requests.record_schema import (
    EmployeeRequestListRead,
    EmployeeRequestRead,
    EmployeeRequestReview,
)


class HRRequestCreate(BaseModel):
    requested_date: date = Field(default_factory=date.today)
    request_type: str
    title: str = Field(min_length=1, max_length=255)
    description: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    requested_amount: Decimal | None = Field(default=None, ge=0)
    request_data: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_request(self):
        self.request_type = self.request_type.upper()
        if self.request_type not in REQUEST_TYPES:
            raise ValueError(f"request_type must be one of: {', '.join(REQUEST_TYPES)}")
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError("end_date cannot be before start_date.")
        if self.request_type == "OVERTIME":
            hours = self.request_data.get("hours")
            if hours is None or Decimal(str(hours)) <= 0:
                raise ValueError("OVERTIME request_data.hours must be greater than 0.")
        if self.request_type in {"SALARY_ADVANCE", "REIMBURSEMENT"}:
            if self.requested_amount is None or self.requested_amount <= 0:
                raise ValueError("requested_amount is required for this request type.")
        return self


class HRRequestUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    requested_amount: Decimal | None = Field(default=None, ge=0)
    request_data: dict[str, Any] | None = None


__all__ = [
    "HRRequestCreate",
    "HRRequestUpdate",
    "EmployeeRequestRead",
    "EmployeeRequestListRead",
    "EmployeeRequestReview",
]
