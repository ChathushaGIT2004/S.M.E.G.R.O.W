from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session
from app.core.api_response import APIResponse
from app.core.session import get_db
from app.core.business_context import business_context, request_meta
from app.domains.finance.transactions.schema import FinancialTransactionCreate, FinancialTransactionListRead, FinancialTransactionRead, ReversalRequest
from app.domains.finance.transactions.service import service

router = APIRouter(prefix="/financial-transactions", tags=["Financial Transactions"])

@router.post("", response_model=APIResponse[FinancialTransactionRead])
def create_transaction(payload: FinancialTransactionCreate, request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, _ = business_context(request); ip, device = request_meta(request)
    return service.create(db, payload=payload, business_id=business_id, business_user_id=business_user_id, ip_address=ip, device_info=device)

@router.get("", response_model=APIResponse[FinancialTransactionListRead])
def list_transactions(request: Request, skip: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=500), transaction_type: str | None = None, status: str | None = None, reference_type: str | None = None, db: Session = Depends(get_db)):
    business_id, _, _ = business_context(request)
    return service.list(db, business_id=business_id, skip=skip, limit=limit, transaction_type=transaction_type, status=status, reference_type=reference_type)

@router.get("/{transaction_id}", response_model=APIResponse[FinancialTransactionRead])
def get_transaction(transaction_id: int, request: Request, db: Session = Depends(get_db)):
    business_id, _, _ = business_context(request)
    return service.get(db, transaction_id=transaction_id, business_id=business_id)

@router.post("/{transaction_id}/reverse", response_model=APIResponse[FinancialTransactionRead])
def reverse_transaction(transaction_id: int, payload: ReversalRequest, request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, _ = business_context(request); ip, device = request_meta(request)
    return service.reverse(db, transaction_id=transaction_id, payload=payload, business_id=business_id, business_user_id=business_user_id, ip_address=ip, device_info=device)
