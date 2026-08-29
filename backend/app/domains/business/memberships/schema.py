from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.domains.hr.constants import BUSINESS_ROLES, EMPLOYMENT_TYPES, PERMISSION_PROFILES


class BusinessUserCreate(BaseModel):
    user_id: int
    business_id: int
    role: str
    is_primary_owner: bool = False
    invited_by: int | None = None
    invited_at: datetime | None = None
    accepted_at: datetime | None = None
    employment_type: str | None = None
    permission_profile: str | None = None
    role_data: dict[str, Any] = Field(default_factory=dict)
    permission_overrides: dict[str, bool] = Field(default_factory=dict)
    joined_date: date | None = None
    resigned_date: date | None = None
    status: str = "ACTIVE"

    @model_validator(mode="after")
    def validate_classifications(self):
        self.role = self.role.upper()
        if self.role not in BUSINESS_ROLES:
            raise ValueError(f"role must be one of: {', '.join(BUSINESS_ROLES)}")
        if self.role == "EMPLOYEE":
            if self.employment_type:
                self.employment_type = self.employment_type.upper()
                if self.employment_type not in EMPLOYMENT_TYPES:
                    raise ValueError("Invalid employment_type.")
            if self.permission_profile:
                self.permission_profile = self.permission_profile.upper()
                if self.permission_profile not in PERMISSION_PROFILES:
                    raise ValueError("Invalid permission_profile.")
        else:
            self.employment_type = None
            self.permission_profile = None
        self.status = self.status.upper()
        return self


class BusinessUserUpdate(BaseModel):
    role: str | None = None
    employment_type: str | None = None
    permission_profile: str | None = None
    role_data: dict[str, Any] | None = None
    permission_overrides: dict[str, bool] | None = None
    joined_date: date | None = None
    resigned_date: date | None = None
    status: str | None = None


class BusinessUserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    business_user_id: int
    user_id: int
    business_id: int
    role: str
    is_primary_owner: bool = False
    invited_by: int | None = None
    invited_at: datetime | None = None
    accepted_at: datetime | None = None
    employment_type: str | None = None
    permission_profile: str | None = None
    role_data: dict[str, Any] = Field(default_factory=dict)
    permission_overrides: dict[str, bool] = Field(default_factory=dict)
    joined_date: date | None = None
    resigned_date: date | None = None
    status: str
    created_at: datetime
    updated_at: datetime
