from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

MoneyAccount = Literal["CASH", "BANK"]

class LoanCreate(BaseModel):
    loan_name: str = Field(min_length=1,max_length=255)
    lender: str | None = Field(default=None,max_length=255)
    principal_amount: Decimal = Field(gt=0)
    interest_rate: Decimal | None = Field(default=None,ge=0)
    start_date: date = Field(default_factory=date.today)
    term_months: int | None = Field(default=None,gt=0)
    received_to: MoneyAccount = "BANK"
    notes: str | None = Field(default=None,max_length=500)

class LoanPaymentCreate(BaseModel):
    payment_date: date = Field(default_factory=date.today)
    principal_amount: Decimal = Field(gt=0)
    interest_amount: Decimal = Field(default=Decimal("0"),ge=0)
    paid_from: MoneyAccount = "BANK"
    notes: str | None = Field(default=None,max_length=500)

class LoanPaymentRead(BaseModel):
    model_config=ConfigDict(from_attributes=True)
    payment_id:int
    loan_id:int
    business_id:int
    payment_date:date
    principal_amount:Decimal
    interest_amount:Decimal
    total_amount:Decimal
    paid_from:str
    notes:str|None=None
    transaction_id:int|None=None
    created_at:datetime
    created_by:int|None=None

class LoanRead(BaseModel):
    model_config=ConfigDict(from_attributes=True)
    loan_id:int
    business_id:int
    loan_name:str
    lender:str|None=None
    principal_amount:Decimal
    outstanding_principal:Decimal
    interest_rate:Decimal|None=None
    start_date:date
    term_months:int|None=None
    received_to:str
    notes:str|None=None
    receipt_transaction_id:int|None=None
    status:str
    created_at:datetime
    updated_at:datetime
    created_by:int|None=None
    updated_by:int|None=None
    payments:list[LoanPaymentRead]=Field(default_factory=list)

class LoanListRead(BaseModel):
    items:list[LoanRead]
    total:int
