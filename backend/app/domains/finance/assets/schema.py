from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

FundingSource = Literal["CASH","BANK","ACCOUNTS_PAYABLE","LOAN_PAYABLE","OWNER_CAPITAL"]
MoneyAccount = Literal["CASH","BANK"]

class AssetCreate(BaseModel):
    asset_name: str = Field(min_length=1, max_length=255)
    category: str | None = Field(default=None, max_length=100)
    description: str | None = None
    purchase_date: date
    purchase_cost: Decimal = Field(gt=0)
    current_value: Decimal | None = Field(default=None, ge=0)
    depreciation_method: str | None = Field(default=None, max_length=100)
    useful_life_years: int | None = Field(default=None, gt=0)
    funding_source: FundingSource = "BANK"

class AssetUpdate(BaseModel):
    asset_name: str | None = Field(default=None, min_length=1, max_length=255)
    category: str | None = Field(default=None, max_length=100)
    description: str | None = None
    depreciation_method: str | None = Field(default=None, max_length=100)
    useful_life_years: int | None = Field(default=None, gt=0)

class AssetDepreciateRequest(BaseModel):
    depreciation_amount: Decimal = Field(gt=0)
    depreciation_date: date = Field(default_factory=date.today)
    note: str | None = Field(default=None, max_length=500)

class AssetDisposeRequest(BaseModel):
    disposed_date: date = Field(default_factory=date.today)
    disposal_amount: Decimal = Field(default=Decimal("0"), ge=0)
    received_to: MoneyAccount = "BANK"
    note: str | None = Field(default=None, max_length=500)

class AssetRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    asset_id: int
    business_id: int
    asset_name: str
    category: str | None = None
    description: str | None = None
    purchase_date: date
    purchase_cost: Decimal
    current_value: Decimal
    depreciation_method: str | None = None
    useful_life_years: int | None = None
    funding_source: str | None = None
    status: str
    disposed_date: date | None = None
    disposal_amount: Decimal | None = None
    disposal_received_to: str | None = None
    created_at: datetime
    updated_at: datetime
    created_by: int | None = None
    updated_by: int | None = None

class AssetListRead(BaseModel):
    items: list[AssetRead]
    total: int
    skip: int
    limit: int
