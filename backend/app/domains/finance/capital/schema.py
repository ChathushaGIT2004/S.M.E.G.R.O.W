from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

MoneyAccount = Literal["CASH", "BANK"]

class CapitalContributionCreate(BaseModel):
    amount: Decimal = Field(gt=0)
    contribution_date: date = Field(default_factory=date.today)
    received_to: MoneyAccount = "BANK"
    description: str | None = Field(default=None, max_length=500)

class CapitalContributionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    contribution_id: int
    business_id: int
    contribution_date: date
    amount: Decimal
    received_to: str
    description: str | None = None
    transaction_id: int | None = None
    status: str
    created_at: datetime
    created_by: int | None = None

class CapitalContributionListRead(BaseModel):
    items: list[CapitalContributionRead]
    total: int
