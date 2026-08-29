from __future__ import annotations

from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field


class HRHeadcountRead(BaseModel):
    total_employees: int
    active_employees: int
    inactive_employees: int
    employment_types: dict[str, int]
    permission_profiles: dict[str, int]


class HRPayrollSummaryRead(BaseModel):
    configured_monthly_salary_commitment: Decimal
    latest_period_payroll_total: Decimal
    latest_period_overtime_total: Decimal


class HRRequestSummaryRead(BaseModel):
    pending_total: int
    by_type: dict[str, int]


class HRDashboardRead(BaseModel):
    business_id: int
    headcount: HRHeadcountRead
    payroll: HRPayrollSummaryRead
    requests: HRRequestSummaryRead
    workforce: dict[str, Any] | None = None
