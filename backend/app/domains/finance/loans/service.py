from datetime import datetime, timezone
from decimal import Decimal
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.models.loan import Loan
from app.models.financial_transaction import FinancialTransaction
from app.domains.accounting.core.service import accounting_service
from app.core.activity import write_activity
from app.domains.finance.transactions.service import service as transaction_service
from .schema import LoanCreate, LoanListRead, LoanPaymentCreate, LoanPaymentRead, LoanRead


class LoanService:
    def _get(self, db: Session, *, loan_id: int, business_id: int, lock=False):
        stmt = select(Loan).where(Loan.loan_id == loan_id, Loan.business_id == business_id)
        if lock: stmt = stmt.with_for_update()
        loan = db.scalar(stmt)
        if loan is None: raise HTTPException(status_code=404, detail="Loan not found.")
        return loan

    @staticmethod
    def _payment_read(tx: FinancialTransaction) -> LoanPaymentRead:
        data = dict(tx.transaction_data or {})
        return LoanPaymentRead(
            payment_id=tx.transaction_id,
            loan_id=int(tx.reference_id or data.get("loan_id") or 0),
            business_id=tx.business_id,
            payment_date=tx.transaction_date,
            principal_amount=Decimal(str(data.get("principal_amount", 0))),
            interest_amount=Decimal(str(data.get("interest_amount", 0))),
            total_amount=tx.transaction_amount,
            paid_from=tx.transaction_method,
            notes=tx.description,
            transaction_id=tx.transaction_id,
            created_at=tx.created_at,
            created_by=tx.created_by,
        )

    def _read(self, db, loan):
        payments = list(db.scalars(
            select(FinancialTransaction).where(
                FinancialTransaction.business_id == loan.business_id,
                FinancialTransaction.transaction_type == "LOAN_PAYMENT",
                FinancialTransaction.reference_type == "LOAN",
                FinancialTransaction.reference_id == loan.loan_id,
            ).order_by(FinancialTransaction.transaction_id)
        ).all())
        return LoanRead(**{c.name: getattr(loan, c.name) for c in Loan.__table__.columns}, payments=[self._payment_read(x) for x in payments])

    def create(self, db: Session, *, payload: LoanCreate, business_id: int, business_user_id: int, ip_address=None, device_info=None):
        loan = Loan(business_id=business_id, loan_name=payload.loan_name, lender=payload.lender, principal_amount=payload.principal_amount, outstanding_principal=payload.principal_amount, interest_rate=payload.interest_rate, start_date=payload.start_date, term_months=payload.term_months, received_to=payload.received_to, notes=payload.notes, status="ACTIVE", created_by=business_user_id, updated_by=business_user_id)
        db.add(loan); db.flush()
        tx = transaction_service.create_entity(db, business_id=business_id, business_user_id=business_user_id, transaction_type="LOAN_RECEIPT", transaction_date=payload.start_date, transaction_method=payload.received_to, transaction_amount=payload.principal_amount, transaction_purpose=payload.loan_name, reference_type="LOAN", reference_id=loan.loan_id, description=payload.notes, transaction_data={"loan_id": loan.loan_id, "lender": payload.lender})
        loan.receipt_transaction_id = tx.transaction_id
        settings = accounting_service.ensure_defaults(db, business_id=business_id, business_user_id=business_user_id)
        cash_account = accounting_service.account_for_method(settings, payload.received_to)
        _, journal = accounting_service.generate_event(db, business_id=business_id, business_user_id=business_user_id, source_type="LOAN", source_id=loan.loan_id, event_type="LOAN_RECEIVED", entry_date=payload.start_date, description=f"Loan received: {loan.loan_name}", lines=[
            {"account_id": cash_account, "debit_amount": payload.principal_amount, "credit_amount": 0, "description": "Loan proceeds received"},
            {"account_id": settings.loan_payable_account_id, "debit_amount": 0, "credit_amount": payload.principal_amount, "description": "Loan principal liability"},
        ], metadata={"transaction_id": tx.transaction_id, "lender": payload.lender})
        write_activity(db, business_id=business_id, business_user_id=business_user_id, module_type="LOAN", action_type="LOAN_CREATE", description="Loan recorded and accounting draft generated.", entity_id=loan.loan_id, new_value={"principal": float(loan.principal_amount), "journal_id": journal.journal_id}, ip_address=ip_address, device_info=device_info)
        db.commit(); db.refresh(loan)
        return APIResponse(success=True, message="Loan recorded. Accounting draft is awaiting confirmation.", data=self._read(db, loan), error=None)

    def get(self, db, *, loan_id, business_id):
        return APIResponse(success=True, message="Loan retrieved successfully.", data=self._read(db, self._get(db, loan_id=loan_id, business_id=business_id)), error=None)

    def list(self, db, *, business_id, status=None):
        stmt = select(Loan).where(Loan.business_id == business_id)
        if status: stmt = stmt.where(Loan.status == status.upper())
        loans = list(db.scalars(stmt.order_by(Loan.loan_id.desc())).all())
        return APIResponse(success=True, message="Loans retrieved successfully.", data=LoanListRead(items=[self._read(db, x) for x in loans], total=len(loans)), error=None)

    def pay(self, db: Session, *, loan_id: int, payload: LoanPaymentCreate, business_id: int, business_user_id: int, ip_address=None, device_info=None):
        loan = self._get(db, loan_id=loan_id, business_id=business_id, lock=True)
        if loan.status != "ACTIVE": raise HTTPException(status_code=400, detail="Only ACTIVE loans can receive payments.")
        principal = Decimal(str(payload.principal_amount)); interest = Decimal(str(payload.interest_amount)); outstanding = Decimal(str(loan.outstanding_principal))
        if principal > outstanding: raise HTTPException(status_code=400, detail=f"Principal payment exceeds outstanding principal ({outstanding}).")
        total = (principal + interest).quantize(Decimal("0.01"))
        tx = transaction_service.create_entity(
            db, business_id=business_id, business_user_id=business_user_id,
            transaction_type="LOAN_PAYMENT", transaction_date=payload.payment_date,
            transaction_method=payload.paid_from, transaction_amount=total,
            transaction_purpose=f"Loan payment: {loan.loan_name}",
            reference_type="LOAN", reference_id=loan.loan_id, description=payload.notes,
            transaction_data={"loan_id": loan.loan_id, "principal_amount": str(principal), "interest_amount": str(interest)},
        )
        loan.outstanding_principal = outstanding - principal; loan.updated_by = business_user_id
        if Decimal(str(loan.outstanding_principal)) == 0: loan.status = "PAID"
        settings = accounting_service.ensure_defaults(db, business_id=business_id, business_user_id=business_user_id)
        credit_account = accounting_service.account_for_method(settings, payload.paid_from)
        lines = [{"account_id": settings.loan_payable_account_id, "debit_amount": principal, "credit_amount": 0, "description": "Loan principal repaid"}]
        if interest > 0: lines.append({"account_id": settings.interest_expense_account_id, "debit_amount": interest, "credit_amount": 0, "description": "Loan interest expense"})
        lines.append({"account_id": credit_account, "debit_amount": 0, "credit_amount": total, "description": "Loan payment"})
        _, journal = accounting_service.generate_event(db, business_id=business_id, business_user_id=business_user_id, source_type="LOAN_PAYMENT", source_id=tx.transaction_id, event_type="LOAN_REPAYMENT", entry_date=payload.payment_date, description=f"Loan repayment: {loan.loan_name}", lines=lines, metadata={"loan_id": loan.loan_id, "transaction_id": tx.transaction_id})
        write_activity(db, business_id=business_id, business_user_id=business_user_id, module_type="LOAN", action_type="LOAN_PAYMENT", description="Loan repayment recorded and accounting draft generated.", entity_id=loan.loan_id, new_value={"payment_id": tx.transaction_id, "principal": float(principal), "interest": float(interest), "journal_id": journal.journal_id}, ip_address=ip_address, device_info=device_info)
        db.commit(); db.refresh(loan)
        return APIResponse(success=True, message="Loan payment recorded. Accounting draft is awaiting confirmation.", data=self._read(db, loan), error=None)


service = LoanService()
