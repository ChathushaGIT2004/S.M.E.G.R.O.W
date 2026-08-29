from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.business_user import BusinessUser
from app.models.payroll import Payroll
from app.models.request_log import EmployeeRequest


class HRPayrollRepository:
    def employee(
        self,
        db: Session,
        *,
        business_id: int,
        business_user_id: int,
    ) -> BusinessUser | None:
        return db.scalar(
            select(BusinessUser).where(
                BusinessUser.business_id == business_id,
                BusinessUser.business_user_id == business_user_id,
                func.upper(BusinessUser.role) == "EMPLOYEE",
            )
        )

    def approved_overtime_hours(
        self,
        db: Session,
        *,
        business_id: int,
        business_user_id: int,
        start_date: date,
        end_date: date,
    ) -> Decimal:
        rows = db.scalars(
            select(EmployeeRequest).where(
                EmployeeRequest.business_id == business_id,
                EmployeeRequest.requested_by == business_user_id,
                func.upper(EmployeeRequest.request_type) == "OVERTIME",
                func.upper(EmployeeRequest.status) == "APPROVED",
                EmployeeRequest.requested_date >= start_date,
                EmployeeRequest.requested_date <= end_date,
            )
        ).all()
        total = Decimal("0")
        for row in rows:
            data = row.request_data if isinstance(row.request_data, dict) else {}
            try:
                total += Decimal(str(data.get("hours") or 0))
            except Exception:
                continue
        return total

    def create_payroll(self, db: Session, payroll: Payroll) -> Payroll:
        db.add(payroll)
        db.flush()
        return payroll


repository = HRPayrollRepository()
