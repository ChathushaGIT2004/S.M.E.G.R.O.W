from datetime import datetime
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class SupplierCreate(BaseModel):
    supplier_name: str = Field(min_length=1, max_length=255)
    category: str | None = Field(default=None, max_length=100)
    contact_person: str | None = Field(default=None, max_length=150)
    contact_number: str | None = Field(default=None, max_length=30)
    email: EmailStr | None = None
    address: str | None = None


class SupplierUpdate(BaseModel):
    supplier_name: str | None = Field(default=None, min_length=1, max_length=255)
    category: str | None = Field(default=None, max_length=100)
    contact_person: str | None = Field(default=None, max_length=150)
    contact_number: str | None = Field(default=None, max_length=30)
    email: EmailStr | None = None
    address: str | None = None
    status: str | None = Field(default=None, max_length=30)


class SupplierRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    supplier_id: int
    business_id: int
    supplier_name: str
    category: str | None = None
    contact_person: str | None = None
    contact_number: str | None = None
    email: str | None = None
    address: str | None = None
    status: str
    created_at: datetime
    updated_at: datetime
    created_by: int | None = None
    updated_by: int | None = None


class SupplierListRead(BaseModel):
    items: list[SupplierRead]
    total: int
    skip: int
    limit: int
