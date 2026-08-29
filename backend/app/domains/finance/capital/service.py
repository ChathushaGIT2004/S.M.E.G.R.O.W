from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.core.activity import write_activity
from app.models.financial_transaction import FinancialTransaction
from app.domains.accounting.core.service import accounting_service
from app.domains.finance.transactions.service import service as transaction_service
from .schema import CapitalContributionCreate, CapitalContributionListRead, CapitalContributionRead


class CapitalService:
    """Owner capital is a financial transaction, not a second financial ledger.

    Public API remains /capital and still returns CapitalContributionRead, but
    persistence is consolidated into financial_transactions.
    """

    @staticmethod
    def _read(tx: FinancialTransaction) -> CapitalContributionRead:
        data = dict(tx.transaction_data or {})
        return CapitalContributionRead(
            contribution_id=tx.transaction_id,
            business_id=tx.business_id,
            contribution_date=tx.transaction_date,
            amount=tx.transaction_amount,
            received_to=tx.transaction_method,
            description=tx.description,
            transaction_id=tx.transaction_id,
            status=tx.status,
            created_at=tx.created_at,
            created_by=tx.created_by,
        )

    def create(self, db: Session, *, payload: CapitalContributionCreate, business_id: int, business_user_id: int, ip_address=None, device_info=None):
        tx = transaction_service.create_entity(
            db, business_id=business_id, business_user_id=business_user_id,
            transaction_type="CAPITAL", transaction_date=payload.contribution_date,
            transaction_method=payload.received_to, transaction_amount=payload.amount,
            transaction_purpose="Owner capital contribution",
            description=payload.description,
            transaction_data={"kind": "CAPITAL_CONTRIBUTION", "received_to": payload.received_to},
        )
        tx.reference_type = "CAPITAL_CONTRIBUTION"
        tx.reference_id = tx.transaction_id

        settings = accounting_service.ensure_defaults(db, business_id=business_id, business_user_id=business_user_id)
        debit_account = accounting_service.account_for_method(settings, payload.received_to)
        _, journal = accounting_service.generate_event(
            db, business_id=business_id, business_user_id=business_user_id,
            source_type="CAPITAL_CONTRIBUTION", source_id=tx.transaction_id,
            event_type="CAPITAL_RECEIVED", entry_date=payload.contribution_date,
            description=f"Owner capital contribution #{tx.transaction_id}",
            lines=[
                {"account_id": debit_account, "debit_amount": payload.amount, "credit_amount": 0, "description": "Capital received"},
                {"account_id": settings.owner_capital_account_id, "debit_amount": 0, "credit_amount": payload.amount, "description": "Owner capital"},
            ],
            metadata={"transaction_id": tx.transaction_id, "received_to": payload.received_to},
        )
        write_activity(
            db, business_id=business_id, business_user_id=business_user_id,
            module_type="CAPITAL", action_type="CAPITAL_CREATE",
            description="Capital contribution recorded and accounting draft generated.",
            entity_id=tx.transaction_id,
            new_value={"amount": float(tx.transaction_amount), "journal_id": journal.journal_id},
            ip_address=ip_address, device_info=device_info,
        )
        db.commit(); db.refresh(tx)
        return APIResponse(success=True, message="Capital contribution recorded. Accounting draft is awaiting confirmation.", data=self._read(tx), error=None)

    def list(self, db: Session, *, business_id: int):
        items = list(db.scalars(
            select(FinancialTransaction).where(
                FinancialTransaction.business_id == business_id,
                FinancialTransaction.transaction_type == "CAPITAL",
                FinancialTransaction.reference_type == "CAPITAL_CONTRIBUTION",
            ).order_by(FinancialTransaction.transaction_id.desc())
        ).all())
        reads = [self._read(x) for x in items]
        return APIResponse(success=True, message="Capital contributions retrieved successfully.", data=CapitalContributionListRead(items=reads, total=len(reads)), error=None)


service = CapitalService()
