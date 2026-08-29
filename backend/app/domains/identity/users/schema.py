from datetime import date, datetime

from pydantic import BaseModel, ConfigDict


class UserCreate(BaseModel):
    name: str
    nic: str | None = None
    dob: date | None = None
    email: str
    phone: str | None = None
    address: str | None = None
    bank_acc_no: str | None = None
    status: str = "ACTIVE"


class UserUpdate(BaseModel):
    # Email and account status are intentionally not editable from the personal profile.
    name: str | None = None
    nic: str | None = None
    dob: date | None = None
    phone: str | None = None
    address: str | None = None
    bank_acc_no: str | None = None


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: int
    name: str
    nic: str | None = None
    dob: date | None = None
    email: str
    phone: str | None = None
    address: str | None = None
    profile_image_url: str | None = None
    bank_acc_no: str | None = None
    status: str

    created_at: datetime
    updated_at: datetime