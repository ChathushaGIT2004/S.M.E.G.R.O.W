from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.models.financial_transaction import FinancialTransaction


class FinancialTransactionRepository:
    def get_for_business(self, db: Session, *, transaction_id: int, business_id: int, lock: bool = False) -> FinancialTransaction | None:
        stmt = select(FinancialTransaction).where(FinancialTransaction.transaction_id == transaction_id, FinancialTransaction.business_id == business_id)
        if lock: stmt = stmt.with_for_update()
        return db.scalar(stmt)

    def list_for_business(self, db: Session, *, business_id: int, skip: int, limit: int, transaction_type: str | None, status: str | None, reference_type: str | None) -> list[FinancialTransaction]:
        stmt = select(FinancialTransaction).where(FinancialTransaction.business_id == business_id)
        if transaction_type: stmt = stmt.where(FinancialTransaction.transaction_type == transaction_type.upper())
        if status: stmt = stmt.where(FinancialTransaction.status == status.upper())
        if reference_type: stmt = stmt.where(FinancialTransaction.reference_type == reference_type.upper())
        return list(db.scalars(stmt.order_by(FinancialTransaction.transaction_id.desc()).offset(skip).limit(limit)).all())

    def count_for_business(self, db: Session, *, business_id: int, transaction_type: str | None, status: str | None, reference_type: str | None) -> int:
        stmt = select(func.count()).select_from(FinancialTransaction).where(FinancialTransaction.business_id == business_id)
        if transaction_type: stmt = stmt.where(FinancialTransaction.transaction_type == transaction_type.upper())
        if status: stmt = stmt.where(FinancialTransaction.status == status.upper())
        if reference_type: stmt = stmt.where(FinancialTransaction.reference_type == reference_type.upper())
        return int(db.scalar(stmt) or 0)

repository = FinancialTransactionRepository()
