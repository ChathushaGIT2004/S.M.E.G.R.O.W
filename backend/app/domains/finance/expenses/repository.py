from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.models.expense import Expense


class ExpenseRepository:
    def get_for_business(self, db: Session, *, expense_id: int, business_id: int, lock: bool = False) -> Expense | None:
        stmt = select(Expense).where(Expense.expense_id == expense_id, Expense.business_id == business_id)
        if lock: stmt = stmt.with_for_update()
        return db.scalar(stmt)

    def list_for_business(self, db: Session, *, business_id: int, skip: int, limit: int, status: str | None, expense_type: str | None) -> list[Expense]:
        stmt = select(Expense).where(Expense.business_id == business_id)
        if status: stmt = stmt.where(Expense.status == status.upper())
        if expense_type: stmt = stmt.where(Expense.expense_type == expense_type)
        return list(db.scalars(stmt.order_by(Expense.expense_date.desc(), Expense.expense_id.desc()).offset(skip).limit(limit)).all())

    def count_for_business(self, db: Session, *, business_id: int, status: str | None, expense_type: str | None) -> int:
        stmt = select(func.count()).select_from(Expense).where(Expense.business_id == business_id)
        if status: stmt = stmt.where(Expense.status == status.upper())
        if expense_type: stmt = stmt.where(Expense.expense_type == expense_type)
        return int(db.scalar(stmt) or 0)

repository = ExpenseRepository()
