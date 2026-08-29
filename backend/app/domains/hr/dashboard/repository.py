from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.business_user import BusinessUser
from app.models.payroll import Payroll
from app.models.request_log import EmployeeRequest


class HRDashboardRepository:
    def employees(self, db: Session, *, business_id: int) -> list[BusinessUser]:
        return list(
            db.scalars(
                select(BusinessUser).where(
                    BusinessUser.business_id == business_id,
                    func.upper(BusinessUser.role) == "EMPLOYEE",
                )
            ).all()
        )

    def payroll_totals(self, db: Session, *, business_id: int, days: int = 90) -> tuple[Decimal, Decimal]:
        start = date.today() - timedelta(days=days - 1)
        total, overtime = db.execute(
            select(
                func.coalesce(func.sum(Payroll.total_pay), 0),
                func.coalesce(func.sum(Payroll.overtime_pay), 0),
            ).where(
                Payroll.business_id == business_id,
                Payroll.payperiod_end_date >= start,
                Payroll.status.in_(["APPROVED", "PAID"]),
            )
        ).one()
        return Decimal(str(total or 0)), Decimal(str(overtime or 0))

    def pending_requests(self, db: Session, *, business_id: int) -> list[EmployeeRequest]:
        return list(
            db.scalars(
                select(EmployeeRequest).where(
                    EmployeeRequest.business_id == business_id,
                    func.upper(EmployeeRequest.status) == "PENDING",
                )
            ).all()
        )


repository = HRDashboardRepository()
