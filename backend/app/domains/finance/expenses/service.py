from fastapi import HTTPException
from sqlalchemy.orm import Session
from app.core.api_response import APIResponse
from app.integrations.ml_client import MLClient
from app.models.expense import Expense
from app.core.activity import write_activity
from app.domains.finance.transactions.service import service as transaction_service
from app.domains.accounting.core.service import accounting_service
from .repository import repository
from .schema import ExpenseClassificationRead, ExpenseClassificationRequest, ExpenseCreate, ExpenseListRead, ExpensePayRequest, ExpenseRead, ExpenseReviewRequest, ExpenseUpdate


class ExpenseService:
    def __init__(self):
        self.ml = MLClient()

    def classify(self, payload: ExpenseClassificationRequest) -> APIResponse:
        result = self.ml.expense_classification(
            description=payload.description,
            business_category=payload.business_category,
            amount=float(payload.amount) if payload.amount is not None else None,
        )
        return APIResponse(
            success=True,
            message="Expense classification generated. Confirm or change it before saving the expense.",
            data=ExpenseClassificationRead(**result),
            error=None,
        )

    def _get(self, db: Session, *, expense_id: int, business_id: int, lock: bool = False) -> Expense:
        entity = repository.get_for_business(db, expense_id=expense_id, business_id=business_id, lock=lock)
        if entity is None: raise HTTPException(status_code=404, detail="Expense not found.")
        return entity

    def create(self, db: Session, *, payload: ExpenseCreate, business_id: int, business_user_id: int, ip_address=None, device_info=None) -> APIResponse:
        entity = Expense(business_id=business_id, **payload.model_dump(), status="PENDING", created_by=business_user_id, updated_by=business_user_id)
        db.add(entity); db.flush()
        write_activity(db, business_id=business_id, business_user_id=business_user_id, module_type="EXPENSE", action_type="EXPENSE_CREATE", description="Expense created for review.", entity_id=entity.expense_id, new_value={"amount": float(entity.expense_amount), "type": entity.expense_type}, ip_address=ip_address, device_info=device_info)
        db.commit(); db.refresh(entity)
        return APIResponse(success=True, message="Expense created successfully.", data=ExpenseRead.model_validate(entity), error=None)

    def get(self, db: Session, *, expense_id: int, business_id: int) -> APIResponse:
        return APIResponse(success=True, message="Expense retrieved successfully.", data=ExpenseRead.model_validate(self._get(db, expense_id=expense_id, business_id=business_id)), error=None)

    def list(self, db: Session, *, business_id: int, skip: int, limit: int, status: str | None, expense_type: str | None) -> APIResponse:
        items = repository.list_for_business(db, business_id=business_id, skip=skip, limit=limit, status=status, expense_type=expense_type)
        total = repository.count_for_business(db, business_id=business_id, status=status, expense_type=expense_type)
        return APIResponse(success=True, message="Expenses retrieved successfully.", data=ExpenseListRead(items=[ExpenseRead.model_validate(x) for x in items], total=total, skip=skip, limit=limit), error=None)

    def update(self, db: Session, *, expense_id: int, payload: ExpenseUpdate, business_id: int, business_user_id: int, ip_address=None, device_info=None) -> APIResponse:
        entity = self._get(db, expense_id=expense_id, business_id=business_id)
        if entity.status != "PENDING": raise HTTPException(status_code=400, detail="Only PENDING expenses can be edited.")
        old = {"type": entity.expense_type, "amount": float(entity.expense_amount)}
        for field, value in payload.model_dump(exclude_unset=True).items(): setattr(entity, field, value)
        entity.updated_by = business_user_id
        write_activity(db, business_id=business_id, business_user_id=business_user_id, module_type="EXPENSE", action_type="EXPENSE_UPDATE", description="Pending expense updated.", entity_id=entity.expense_id, old_value=old, new_value=payload.model_dump(exclude_unset=True), ip_address=ip_address, device_info=device_info)
        db.commit(); db.refresh(entity)
        return APIResponse(success=True, message="Expense updated successfully.", data=ExpenseRead.model_validate(entity), error=None)

    def review(self, db: Session, *, expense_id: int, approved: bool, payload: ExpenseReviewRequest, business_id: int, business_user_id: int, ip_address=None, device_info=None) -> APIResponse:
        entity = self._get(db, expense_id=expense_id, business_id=business_id, lock=True)
        if entity.status != "PENDING": raise HTTPException(status_code=400, detail="Only PENDING expenses can be reviewed.")
        entity.status = "APPROVED" if approved else "REJECTED"; entity.approved_by = business_user_id if approved else None; entity.updated_by = business_user_id
        if payload.notes:
            base = entity.expense_description or ""
            entity.expense_description = (base + f"\nReview note: {payload.notes}").strip()
        action = "EXPENSE_APPROVE" if approved else "EXPENSE_REJECT"
        approval_journal_id = None
        if approved:
            settings = accounting_service.ensure_defaults(db, business_id=business_id, business_user_id=business_user_id)
            _, approval_journal = accounting_service.generate_event(
                db, business_id=business_id, business_user_id=business_user_id,
                source_type="EXPENSE", source_id=entity.expense_id, event_type="EXPENSE_APPROVED",
                entry_date=entity.expense_date, description=f"Expense approved: {entity.expense_type}",
                lines=[
                    {"account_id": settings.operating_expense_account_id, "debit_amount": entity.expense_amount, "credit_amount": 0, "description": entity.expense_description or entity.expense_type},
                    {"account_id": settings.accounts_payable_account_id, "debit_amount": 0, "credit_amount": entity.expense_amount, "description": "Expense payable"},
                ], metadata={"expense_id": entity.expense_id},
            )
            approval_journal_id = approval_journal.journal_id
        write_activity(db, business_id=business_id, business_user_id=business_user_id, module_type="EXPENSE", action_type=action, description=f"Expense {entity.status.lower()}.", entity_id=entity.expense_id, new_value={"status": entity.status, "notes": payload.notes, "accounting_journal_id": approval_journal_id}, ip_address=ip_address, device_info=device_info)
        db.commit(); db.refresh(entity)
        return APIResponse(success=True, message=(f"Expense {entity.status.lower()} successfully." + (" Accounting draft is awaiting confirmation." if approved else "")), data=ExpenseRead.model_validate(entity), error=None)

    def pay(self, db: Session, *, expense_id: int, payload: ExpensePayRequest, business_id: int, business_user_id: int, ip_address=None, device_info=None) -> APIResponse:
        entity = self._get(db, expense_id=expense_id, business_id=business_id, lock=True)
        if entity.status != "APPROVED": raise HTTPException(status_code=400, detail="Only APPROVED expenses can be paid.")
        transaction = transaction_service.create_entity(db, business_id=business_id, business_user_id=business_user_id, transaction_type="EXPENSE", transaction_date=payload.payment_date, transaction_method=payload.transaction_method, transaction_amount=entity.expense_amount, transaction_purpose=entity.expense_type, reference_type="EXPENSE", reference_id=entity.expense_id, description=payload.notes or entity.expense_description)
        entity.status = "PAID"; entity.paid_transaction_id = transaction.transaction_id; entity.updated_by = business_user_id
        settings = accounting_service.ensure_defaults(db, business_id=business_id, business_user_id=business_user_id)
        credit_account = accounting_service.account_for_method(settings, payload.transaction_method)
        _, journal = accounting_service.generate_event(
            db, business_id=business_id, business_user_id=business_user_id,
            source_type="FINANCIAL_TRANSACTION", source_id=transaction.transaction_id, event_type="EXPENSE_PAID",
            entry_date=payload.payment_date, description=f"Expense paid: {entity.expense_type}",
            lines=[
                {"account_id": settings.accounts_payable_account_id, "debit_amount": entity.expense_amount, "credit_amount": 0, "description": "Clear expense payable"},
                {"account_id": credit_account, "debit_amount": 0, "credit_amount": entity.expense_amount, "description": f"Paid via {payload.transaction_method}"},
            ], metadata={"expense_id": entity.expense_id, "transaction_id": transaction.transaction_id},
        )
        write_activity(db, business_id=business_id, business_user_id=business_user_id, module_type="EXPENSE", action_type="EXPENSE_PAY", description="Expense paid; financial transaction and accounting draft created.", entity_id=entity.expense_id, new_value={"transaction_id": transaction.transaction_id, "journal_id": journal.journal_id}, ip_address=ip_address, device_info=device_info)
        db.commit(); db.refresh(entity)
        return APIResponse(success=True, message="Expense paid. Accounting draft is awaiting confirmation.", data=ExpenseRead.model_validate(entity), error=None)

    def delete(self, db: Session, *, expense_id: int, business_id: int, business_user_id: int, ip_address=None, device_info=None) -> APIResponse:
        entity = self._get(db, expense_id=expense_id, business_id=business_id)
        if entity.status != "PENDING": raise HTTPException(status_code=400, detail="Only PENDING expenses can be deleted.")
        write_activity(db, business_id=business_id, business_user_id=business_user_id, module_type="EXPENSE", action_type="EXPENSE_DELETE", description="Pending expense deleted.", entity_id=entity.expense_id, old_value={"amount": float(entity.expense_amount)}, ip_address=ip_address, device_info=device_info)
        db.delete(entity); db.commit()
        return APIResponse(success=True, message="Expense deleted successfully.", data=None, error=None)

service = ExpenseService()
