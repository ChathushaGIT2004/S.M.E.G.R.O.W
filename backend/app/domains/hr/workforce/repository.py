from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.ai_insight import AIInsight
from app.models.business_user import BusinessUser
from app.models.financial_transaction import FinancialTransaction
from app.models.payroll import Payroll
from app.models.request_log import EmployeeRequest


ZERO = Decimal("0")


class HRRepository:
    def active_workforce(self, db: Session, *, business_id: int) -> list[BusinessUser]:
        return list(
            db.scalars(
                select(BusinessUser).where(
                    BusinessUser.business_id == business_id,
                    func.upper(BusinessUser.status) == "ACTIVE",
                )
            ).all()
        )

    def payroll_summary(
        self,
        db: Session,
        *,
        business_id: int,
        start_date: date,
        end_date: date,
    ) -> dict:
        base = (
            select(
                func.coalesce(func.sum(Payroll.total_pay), 0),
                func.coalesce(func.sum(Payroll.overtime_pay), 0),
                func.count(func.distinct(Payroll.business_user_id)),
            )
            .where(
                Payroll.business_id == business_id,
                Payroll.payperiod_end_date >= start_date,
                Payroll.payperiod_start_date <= end_date,
                Payroll.status.in_(["APPROVED", "PAID"]),
            )
        )
        total, overtime, paid_headcount = db.execute(base).one()
        return {
            "total": Decimal(str(total or 0)),
            "overtime": Decimal(str(overtime or 0)),
            "paid_headcount": int(paid_headcount or 0),
        }

    def recorded_owner_capital(self, db: Session, *, business_id: int) -> Decimal:
        amount = db.scalar(
            select(func.coalesce(func.sum(FinancialTransaction.transaction_amount), 0)).where(
                FinancialTransaction.business_id == business_id,
                func.upper(FinancialTransaction.transaction_type) == "CAPITAL",
                func.upper(FinancialTransaction.status) == "COMPLETED",
            )
        )
        return Decimal(str(amount or 0))

    def pending_request_counts(self, db: Session, *, business_id: int) -> dict:
        pending = int(
            db.scalar(
                select(func.count())
                .select_from(EmployeeRequest)
                .where(
                    EmployeeRequest.business_id == business_id,
                    func.upper(EmployeeRequest.status) == "PENDING",
                )
            )
            or 0
        )
        leave = int(
            db.scalar(
                select(func.count())
                .select_from(EmployeeRequest)
                .where(
                    EmployeeRequest.business_id == business_id,
                    func.upper(EmployeeRequest.status) == "PENDING",
                    func.upper(EmployeeRequest.request_type).like("%LEAVE%"),
                )
            )
            or 0
        )
        return {"pending": pending, "leave": leave}

    def latest_insight(
        self,
        db: Session,
        *,
        business_id: int,
        prediction_type: str,
    ) -> AIInsight | None:
        return db.scalar(
            select(AIInsight)
            .where(
                AIInsight.business_id == business_id,
                AIInsight.prediction_type == prediction_type,
                AIInsight.is_active.is_(True),
            )
            .order_by(AIInsight.prediction_id.desc())
            .limit(1)
        )

    def latest_business_signal(self, db: Session, *, business_id: int) -> AIInsight | None:
        # Prefer the trained/weighted business score. Fall back to the rule-based
        # analytics review if the ML score has not been generated yet.
        return self.latest_insight(
            db, business_id=business_id, prediction_type="BUSINESS_SCORE"
        ) or self.latest_insight(
            db,
            business_id=business_id,
            prediction_type="BUSINESS_ANALYTICS_REVIEW",
        )

    def latest_sales_forecast(self, db: Session, *, business_id: int) -> AIInsight | None:
        return self.latest_insight(
            db, business_id=business_id, prediction_type="SALES_FORECAST"
        )


repository = HRRepository()
