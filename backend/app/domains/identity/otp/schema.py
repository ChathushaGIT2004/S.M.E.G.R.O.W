from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID
from pydantic import BaseModel, ConfigDict

class OTPVerificationCreate(BaseModel):
    user_id: int | None = None
    identifier: str
    otp_hash: str
    ip_address: str | None = None
    purpose: str
    expires_at: datetime
    verified_at: datetime | None = None
    attempt_count: int
    status: str
    created_at: datetime

class OTPVerificationUpdate(BaseModel):
    user_id: int | None = None
    identifier: str | None = None
    otp_hash: str | None = None
    ip_address: str | None = None
    purpose: str | None = None
    expires_at: datetime | None = None
    verified_at: datetime | None = None
    attempt_count: int | None = None
    status: str | None = None
    created_at: datetime | None = None

class OTPVerificationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    otp_id: int
    user_id: int | None = None
    identifier: str
    otp_hash: str
    ip_address: str | None = None
    purpose: str
    expires_at: datetime
    verified_at: datetime | None = None
    attempt_count: int
    status: str
    created_at: datetime
