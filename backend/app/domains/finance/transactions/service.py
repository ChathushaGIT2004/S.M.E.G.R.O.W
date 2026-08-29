from decimal import Decimal
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.api_response import APIResponse
from app.models.expense import Expense
from app.models.financial_transaction import FinancialTransaction
from app.models.tax import TaxPaymentRecord
from app.models.payroll import Payroll
from app.models.sales_document import SalesDocument
 
from app.core.activity import write_activity
from app.domains.accounting.core.service import accounting_service
from .repository import repository
from .schema import FinancialTransactionCreate, FinancialTransactionListRead, FinancialTransactionRead, ReversalRequest


class FinancialTransactionService:
    def _validate_reference(self, db: Session, *, business_id: int, reference_type: str | None, reference_id: int | None) -> None:
        if reference_type is None and reference_id is None: return
        if not reference_type or reference_id is None:
            raise HTTPException(status_code=400, detail="reference_type and reference_id must be provided together.")
        ref = reference_type.upper()
        model_map = {
            "EXPENSE": (Expense, Expense.expense_id),
            "SALES_DOCUMENT": (SalesDocument, SalesDocument.document_id),
            "PAYROLL": (Payroll, Payroll.payroll_id),
            "TAX": (TaxPaymentRecord, TaxPaymentRecord.record_id),
            "TAX_PAYMENT": (TaxPaymentRecord, TaxPaymentRecord.record_id),
        }
        target = model_map.get(ref)
        if target is None: return
        model, pk = target
        exists = db.scalar(select(pk).where(pk == reference_id, model.business_id == business_id))
        if exists is None: raise HTTPException(status_code=400, detail="Referenced record does not belong to the active business.")

    def create_entity(self, db: Session, *, business_id: int, business_user_id: int, transaction_type: str, transaction_date, transaction_method: str, transaction_amount, transaction_purpose: str | None = None, reference_type: str | None = None, reference_id: int | None = None, description: str | None = None, transaction_data: dict | None = None) -> FinancialTransaction:
        self._validate_reference(db, business_id=business_id, reference_type=reference_type, reference_id=reference_id)
        entity = FinancialTransaction(
            business_id=business_id,
            transaction_type=transaction_type.upper(),
            transaction_date=transaction_date,
            transaction_method=transaction_method.upper(),
            transaction_amount=transaction_amount,
            transaction_purpose=transaction_purpose,
            reference_type=reference_type.upper() if reference_type else None,
            reference_id=reference_id,
            description=description,
            transaction_data=transaction_data or {},
            status="COMPLETED",
            created_by=business_user_id,
            updated_by=business_user_id,
        )
        db.add(entity); db.flush(); return entity

    def create(self, db: Session, *, payload: FinancialTransactionCreate, business_id: int, business_user_id: int, ip_address=None, device_info=None) -> APIResponse:
        entity = self.create_entity(db, business_id=business_id, business_user_id=business_user_id, **payload.model_dump())
        write_activity(db, business_id=business_id, business_user_id=business_user_id, module_type="FINANCIAL_TRANSACTION", action_type="TRANSACTION_CREATE", description="Financial transaction recorded.", entity_id=entity.transaction_id, new_value={"type": entity.transaction_type, "amount": float(entity.transaction_amount)}, ip_address=ip_address, device_info=device_info)
        db.commit(); db.refresh(entity)
        return APIResponse(success=True, message="Financial transaction created successfully.", data=FinancialTransactionRead.model_validate(entity), error=None)

    def get(self, db: Session, *, transaction_id: int, business_id: int) -> APIResponse:
        entity = repository.get_for_business(db, transaction_id=transaction_id, business_id=business_id)
        if entity is None: raise HTTPException(status_code=404, detail="Financial transaction not found.")
        return APIResponse(success=True, message="Financial transaction retrieved successfully.", data=FinancialTransactionRead.model_validate(entity), error=None)

    def list(self, db: Session, *, business_id: int, skip: int, limit: int, transaction_type: str | None, status: str | None, reference_type: str | None) -> APIResponse:
        items = repository.list_for_business(db, business_id=business_id, skip=skip, limit=limit, transaction_type=transaction_type, status=status, reference_type=reference_type)
        total = repository.count_for_business(db, business_id=business_id, transaction_type=transaction_type, status=status, reference_type=reference_type)
        return APIResponse(success=True, message="Financial transactions retrieved successfully.", data=FinancialTransactionListRead(items=[FinancialTransactionRead.model_validate(x) for x in items], total=total, skip=skip, limit=limit), error=None)

    def reverse(self, db: Session, *, transaction_id: int, payload: ReversalRequest, business_id: int, business_user_id: int, ip_address=None, device_info=None) -> APIResponse:
        original = repository.get_for_business(db, transaction_id=transaction_id, business_id=business_id, lock=True)
        if original is None: raise HTTPException(status_code=404, detail="Financial transaction not found.")
        if original.status == "REVERSED": raise HTTPException(status_code=400, detail="Transaction has already been reversed.")
        if original.reversal_of_transaction_id is not None: raise HTTPException(status_code=400, detail="A reversal transaction cannot be reversed again.")

        # Restore the linked domain state before recording the reversal.
        ref_type = (original.reference_type or "").upper()
        if ref_type == "EXPENSE" and original.reference_id is not None:
            expense = db.scalar(select(Expense).where(Expense.expense_id == original.reference_id, Expense.business_id == business_id))
            if expense is not None and expense.paid_transaction_id == original.transaction_id:
                expense.status = "APPROVED"
                expense.paid_transaction_id = None
                expense.updated_by = business_user_id

        elif ref_type == "PAYROLL" and original.reference_id is not None:
            payroll = db.scalar(select(Payroll).where(Payroll.payroll_id == original.reference_id, Payroll.business_id == business_id))
            if payroll is not None and payroll.paid_transaction_id == original.transaction_id:
                payroll.status = "APPROVED"
                payroll.payment_date = None
                payroll.paid_transaction_id = None

        elif ref_type in {"TAX", "TAX_PAYMENT"} and original.reference_id is not None:
            tax_record = db.scalar(select(TaxPaymentRecord).where(TaxPaymentRecord.record_id == original.reference_id, TaxPaymentRecord.business_id == business_id))
            if tax_record is not None:
                restored_paid = max(Decimal("0"), Decimal(str(tax_record.amount_paid)) - Decimal(str(original.transaction_amount)))
                tax_record.amount_paid = restored_paid
                tax_record.status = "DUE" if restored_paid == 0 else "PARTIALLY_PAID"
                if restored_paid == 0:
                    tax_record.payment_date = None
                if tax_record.paid_transaction_id == original.transaction_id:
                    tax_record.paid_transaction_id = None
                tax_record.updated_by = business_user_id

        elif ref_type == "SALES_DOCUMENT" and original.reference_id is not None:
            document = db.scalar(select(SalesDocument).where(SalesDocument.document_id == original.reference_id, SalesDocument.business_id == business_id))
            if document is not None and document.document_type == "INVOICE":
                restored_paid = max(Decimal("0"), Decimal(str(document.paid_amount)) - Decimal(str(original.transaction_amount)))
                document.paid_amount = restored_paid
                gross = Decimal(str(document.gross_amount))
                document.remaining_amount = max(Decimal("0"), gross - restored_paid)
                document.document_status = "ISSUED" if restored_paid == 0 else "PARTIALLY_PAID"
                document.updated_by = business_user_id

        reversal = FinancialTransaction(
            business_id=business_id,
            transaction_type="REVERSAL",
            transaction_date=payload.transaction_date,
            transaction_method=payload.transaction_method.upper(),
            transaction_amount=original.transaction_amount,
            transaction_purpose=f"Reversal of transaction {original.transaction_id}",
            reference_type=original.reference_type,
            reference_id=original.reference_id,
            description=payload.reason,
            status="COMPLETED",
            reversal_of_transaction_id=original.transaction_id,
            created_by=business_user_id,
            updated_by=business_user_id,
        )
        db.add(reversal); db.flush(); original.status = "REVERSED"; original.updated_by = business_user_id
        reversal_journal = accounting_service.reverse_source_event(
            db, business_id=business_id, business_user_id=business_user_id,
            source_type="FINANCIAL_TRANSACTION", source_id=original.transaction_id,
            original_event_type={
                "SALE_PAYMENT":"INVOICE_PAYMENT",
                "EXPENSE":"EXPENSE_PAID",
                "PAYROLL":"PAYROLL_PAID",
                "TAX_PAYMENT":"TAX_PAYMENT",
            }.get(original.transaction_type.upper(), original.transaction_type.upper()),
            reversal_event_type=f"{original.transaction_type.upper()}_REVERSAL",
            entry_date=payload.transaction_date, reason=f"Reversal of transaction {original.transaction_id}: {payload.reason}",
        )
        write_activity(db, business_id=business_id, business_user_id=business_user_id, module_type="FINANCIAL_TRANSACTION", action_type="TRANSACTION_REVERSE", description="Financial transaction reversed.", entity_id=original.transaction_id, new_value={"reversal_transaction_id": reversal.transaction_id, "reason": payload.reason, "accounting_journal_id": getattr(reversal_journal, "journal_id", None)}, ip_address=ip_address, device_info=device_info)
        db.commit(); db.refresh(reversal)
        return APIResponse(success=True, message="Financial transaction reversed successfully.", data=FinancialTransactionRead.model_validate(reversal), error=None)

service = FinancialTransactionService()
