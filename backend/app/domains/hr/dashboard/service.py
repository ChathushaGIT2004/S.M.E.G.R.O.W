from __future__ import annotations

from collections import Counter
from decimal import Decimal

from fastapi.encoders import jsonable_encoder
from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.domains.hr.dashboard.repository import repository
from app.domains.hr.dashboard.schema import (
    HRDashboardRead,
    HRHeadcountRead,
    HRPayrollSummaryRead,
    HRRequestSummaryRead,
)
from app.domains.hr.workforce.schema import HRWorkforcePlanRequest
from app.domains.hr.workforce.service import service as workforce_service


ZERO = Decimal("0")


def D(value) -> Decimal:
    return Decimal(str(value or 0))


class HRDashboardService:
    @staticmethod
    def _monthly_commitment(employees) -> Decimal:
        total = ZERO
        for employee in employees:
            if str(employee.status).upper() != "ACTIVE":
                continue
            role_data = employee.role_data if isinstance(employee.role_data, dict) else {}
            salary = role_data.get("salary") if isinstance(role_data.get("salary"), dict) else {}
            if str(salary.get("pay_type") or "").upper() == "MONTHLY":
                total += D(salary.get("basic_salary"))
        return total.quantize(Decimal("0.01"))

    def dashboard(
        self,
        db: Session,
        *,
        business_id: int,
        include_workforce: bool = True,
    ) -> APIResponse:
        employees = repository.employees(db, business_id=business_id)
        active = [x for x in employees if str(x.status).upper() == "ACTIVE"]
        employment_types = Counter(str(x.employment_type or "UNSPECIFIED").upper() for x in active)
        profiles = Counter(str(x.permission_profile or "BASIC").upper() for x in active)

        payroll_total, overtime_total = repository.payroll_totals(db, business_id=business_id)
        pending = repository.pending_requests(db, business_id=business_id)
        by_type = Counter(str(x.request_type or "GENERAL").upper() for x in pending)

        workforce = None
        if include_workforce:
            try:
                workforce_plan = workforce_service.build_plan(
                    db,
                    business_id=business_id,
                    payload=HRWorkforcePlanRequest(),
                )
                workforce = jsonable_encoder(workforce_plan.model_dump())
            except Exception as exc:
                # HR dashboard should still work even if accounting/AI data is not ready.
                workforce = {
                    "available": False,
                    "message": "Workforce intelligence is not ready yet.",
                    "reason": str(exc),
                }

        data = HRDashboardRead(
            business_id=business_id,
            headcount=HRHeadcountRead(
                total_employees=len(employees),
                active_employees=len(active),
                inactive_employees=len(employees) - len(active),
                employment_types=dict(employment_types),
                permission_profiles=dict(profiles),
            ),
            payroll=HRPayrollSummaryRead(
                configured_monthly_salary_commitment=self._monthly_commitment(active),
                latest_period_payroll_total=payroll_total.quantize(Decimal("0.01")),
                latest_period_overtime_total=overtime_total.quantize(Decimal("0.01")),
            ),
            requests=HRRequestSummaryRead(
                pending_total=len(pending),
                by_type=dict(by_type),
            ),
            workforce=workforce,
        )
        return APIResponse(
            success=True,
            message="HR dashboard retrieved successfully.",
            data=data,
            error=None,
        )


service = HRDashboardService()
