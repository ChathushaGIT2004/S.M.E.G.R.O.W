from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


class HRWorkforcePlanRequest(BaseModel):
    lookback_days: int = Field(default=90, ge=30, le=365)
    minimum_cash_runway_months: Decimal = Field(default=Decimal("3"), ge=1, le=12)
    target_cash_runway_months: Decimal = Field(default=Decimal("6"), ge=2, le=18)
    max_payroll_to_revenue_percent: Decimal = Field(default=Decimal("30"), ge=5, le=80)
    employer_cost_buffer_percent: Decimal = Field(
        default=Decimal("0"), ge=0, le=50,
        description=(
            "Optional planning-only employer cost buffer percentage. This engine does not post statutory payroll liabilities."
        ),
    )
    include_sales_forecast: bool = True


class HRBusinessSignal(BaseModel):
    score: Decimal
    risk_level: str
    confidence: Decimal
    source: str


class HRSalesForecastSignal(BaseModel):
    available: bool = False
    total_forecast: Decimal | None = None
    confidence: Decimal | None = None
    period_start: date | None = None
    period_end: date | None = None
    status: str | None = None


class HRFinancialCapacity(BaseModel):
    revenue: Decimal
    gross_profit: Decimal
    profit_margin_percent: Decimal
    accounting_net_profit: Decimal
    closing_cash_balance: Decimal
    total_assets: Decimal
    total_liabilities: Decimal
    total_equity: Decimal
    recorded_owner_capital: Decimal
    outstanding_loan_balance: Decimal
    receivables: Decimal


class HRPayrollCapacity(BaseModel):
    active_headcount: int
    paid_headcount: int
    payroll_total: Decimal
    overtime_pay_total: Decimal
    monthly_payroll_run_rate: Decimal
    employer_cost_buffer_percent: Decimal
    monthly_employer_cost_run_rate: Decimal
    payroll_to_revenue_percent: Decimal
    payroll_to_gross_profit_percent: Decimal
    overtime_share_percent: Decimal
    cash_runway_months: Decimal | None = None
    equity_coverage_months: Decimal | None = None
    average_monthly_cost_per_paid_employee: Decimal | None = None
    payroll_source: str


class HRRequestCapacity(BaseModel):
    pending_employee_requests: int
    pending_leave_requests: int


class HRScoreComponents(BaseModel):
    business_health: Decimal
    cash_runway: Decimal
    payroll_burden: Decimal
    profitability: Decimal
    capital_stability: Decimal
    overtime_sustainability: Decimal


class HRWorkforcePlanRead(BaseModel):
    business_id: int
    period_start: date
    period_end: date
    lookback_days: int
    business_signal: HRBusinessSignal
    financial_capacity: HRFinancialCapacity
    payroll_capacity: HRPayrollCapacity
    request_capacity: HRRequestCapacity
    sales_forecast: HRSalesForecastSignal
    score_components: HRScoreComponents
    workforce_affordability_score: Decimal
    workforce_signal: Literal[
        "COST_CONTROL",
        "HOLD_AND_OPTIMIZE",
        "CAUTIOUS_CAPACITY",
        "CAPACITY_AVAILABLE",
        "CAPACITY_PRESSURE",
    ]
    suggested_additional_monthly_payroll_budget: Decimal
    budget_equivalent_additional_headcount: int | None = None
    evidence_confidence: Decimal
    recommendations: list[str]
    warnings: list[str]
    decision_guardrails: list[str]


class HRWorkforcePlanSavedRead(BaseModel):
    prediction_id: int
    plan: HRWorkforcePlanRead
