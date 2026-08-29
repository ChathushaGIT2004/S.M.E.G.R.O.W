from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.domains.accounting.core.constants import AccountingEvent, CashFlowCategory, JournalStatus


class JournalLineInput(BaseModel):
    account_code: str
    debit: Decimal = Decimal("0.00")
    credit: Decimal = Decimal("0.00")
    description: Optional[str] = None


class ManualJournalCreate(BaseModel):
    business_id: int | None = None
    entry_date: date | datetime | None = None
    description: Optional[str] = None
    reference_type: Optional[str] = "MANUAL"
    reference_id: Optional[int] = None
    cash_flow_category: Optional[CashFlowCategory] = None
    status: JournalStatus = JournalStatus.POSTED
    created_by: Optional[int] = None
    lines: list[JournalLineInput] = Field(min_length=2)


class AutoJournalRequest(BaseModel):
    business_id: int | None = None
    event_type: AccountingEvent
    reference_id: Optional[int] = None
    description: Optional[str] = None
    event_date: date | datetime | None = None
    created_by: Optional[int] = None
    amount: Decimal = Decimal("0.00")
    payment_method: str = "CASH"
    paid_amount: Decimal = Decimal("0.00")
    cost_of_goods_sold: Decimal = Decimal("0.00")
    revenue_account_code: Optional[str] = None
    expense_category: Optional[str] = None
    on_credit: bool = False
    principal_amount: Decimal = Decimal("0.00")
    interest_amount: Decimal = Decimal("0.00")
    asset_account_code: Optional[str] = None
    accumulated_depreciation: Decimal = Decimal("0.00")
    book_value: Decimal = Decimal("0.00")
    proceeds: Decimal = Decimal("0.00")

    @model_validator(mode="after")
    def validate_non_negative(self):
        for name in (
            "amount", "paid_amount", "cost_of_goods_sold", "principal_amount",
            "interest_amount", "accumulated_depreciation", "book_value", "proceeds",
        ):
            if getattr(self, name) < 0:
                raise ValueError(f"{name} cannot be negative")
        return self


class AccountCreate(BaseModel):
    account_code: str = Field(min_length=1, max_length=20)
    account_name: str = Field(min_length=1, max_length=100)
    account_type: str
    description: str | None = None
    opening_balance: Decimal = Decimal("0.00")
    is_active: bool = True


class AccountUpdate(BaseModel):
    account_code: str | None = Field(default=None, min_length=1, max_length=20)
    account_name: str | None = Field(default=None, min_length=1, max_length=100)
    account_type: str | None = None
    description: str | None = None
    opening_balance: Decimal | None = None
    is_active: bool | None = None


class JournalRejectRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=1000)


class JournalLineResponse(BaseModel):
    line_id: int
    account_id: int
    account_code: str
    account_name: str
    debit: Decimal
    credit: Decimal
    description: Optional[str] = None


class JournalResponse(BaseModel):
    journal_id: int
    business_id: int
    entry_date: date
    description: Optional[str] = None
    reference_type: Optional[str] = None
    reference_id: Optional[int] = None
    event_type: Optional[str] = None
    status: str
    confirmation_status: str = "NOT_REQUIRED"
    is_auto_generated: bool
    cash_flow_category: Optional[str] = None
    total_debit: Decimal
    total_credit: Decimal
    balanced: bool
    lines: list[JournalLineResponse]


class AccountResponse(BaseModel):
    account_id: int
    business_id: int
    account_code: str
    account_name: str
    account_type: str
    account_subtype: str
    normal_balance: str
    opening_balance: Decimal
    is_cash_account: bool
    is_active: bool
    description: str | None = None


class TrialBalanceLine(BaseModel):
    account_code: str
    account_name: str
    debit: Decimal
    credit: Decimal


class TrialBalanceResponse(BaseModel):
    business_id: int
    as_of_date: date
    lines: list[TrialBalanceLine]
    total_debit: Decimal
    total_credit: Decimal
    balanced: bool


class LedgerActivityLine(BaseModel):
    date: date
    journal_id: int
    reference_type: Optional[str] = None
    reference_id: Optional[int] = None
    description: Optional[str] = None
    debit: Decimal
    credit: Decimal
    running_balance: Decimal


class LedgerActivityResponse(BaseModel):
    business_id: int
    account_code: str
    account_name: str
    opening_balance: Decimal
    closing_balance: Decimal
    lines: list[LedgerActivityLine]


class IncomeStatementResponse(BaseModel):
    business_id: int
    start_date: date
    end_date: date
    revenue: dict
    total_revenue: Decimal
    cost_of_sales: dict
    total_cost_of_sales: Decimal
    gross_profit: Decimal
    operating_expenses: dict
    total_operating_expenses: Decimal
    operating_profit: Decimal
    other_income: dict
    finance_costs: dict
    tax_expense: dict
    net_profit: Decimal


class BalanceSheetResponse(BaseModel):
    business_id: int
    as_of_date: date
    current_assets: dict
    non_current_assets: dict
    contra_assets: dict
    total_assets: Decimal
    current_liabilities: dict
    non_current_liabilities: dict
    total_liabilities: Decimal
    equity: dict
    current_period_profit: Decimal
    total_equity: Decimal
    liabilities_plus_equity: Decimal
    balanced: bool
    difference: Decimal


class CashFlowStatementResponse(BaseModel):
    business_id: int
    start_date: date
    end_date: date
    operating_activities: dict
    investing_activities: dict
    financing_activities: dict
    net_operating_cash_flow: Decimal
    net_investing_cash_flow: Decimal
    net_financing_cash_flow: Decimal
    net_change_in_cash: Decimal
    opening_cash_balance: Decimal
    closing_cash_balance: Decimal
    reconciliation_difference: Decimal
