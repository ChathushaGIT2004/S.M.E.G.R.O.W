from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session
from app.core.api_response import APIResponse
from app.core.session import get_db
from app.core.business_context import business_context, request_meta
from app.domains.finance.expenses.schema import ExpenseClassificationRead, ExpenseClassificationRequest, ExpenseCreate, ExpenseListRead, ExpensePayRequest, ExpenseRead, ExpenseReviewRequest, ExpenseUpdate
from app.domains.finance.expenses.service import service

router = APIRouter(prefix="/expenses", tags=["Expenses"])


@router.post("/classify", response_model=APIResponse[ExpenseClassificationRead])
def classify_expense(payload: ExpenseClassificationRequest, request: Request):
    # business_context is intentionally called even though classification is
    # text-only so this endpoint remains protected by the selected business session.
    business_context(request)
    return service.classify(payload)

@router.post("", response_model=APIResponse[ExpenseRead])
def create_expense(payload: ExpenseCreate, request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, _ = business_context(request); ip, device = request_meta(request)
    return service.create(db, payload=payload, business_id=business_id, business_user_id=business_user_id, ip_address=ip, device_info=device)

@router.get("", response_model=APIResponse[ExpenseListRead])
def list_expenses(request: Request, skip: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=500), status: str | None = None, expense_type: str | None = None, db: Session = Depends(get_db)):
    business_id, _, _ = business_context(request)
    return service.list(db, business_id=business_id, skip=skip, limit=limit, status=status, expense_type=expense_type)

@router.get("/{expense_id}", response_model=APIResponse[ExpenseRead])
def get_expense(expense_id: int, request: Request, db: Session = Depends(get_db)):
    business_id, _, _ = business_context(request); return service.get(db, expense_id=expense_id, business_id=business_id)

@router.patch("/{expense_id}", response_model=APIResponse[ExpenseRead])
def update_expense(expense_id: int, payload: ExpenseUpdate, request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, _ = business_context(request); ip, device = request_meta(request)
    return service.update(db, expense_id=expense_id, payload=payload, business_id=business_id, business_user_id=business_user_id, ip_address=ip, device_info=device)

@router.post("/{expense_id}/approve", response_model=APIResponse[ExpenseRead])
def approve_expense(expense_id: int, payload: ExpenseReviewRequest, request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, _ = business_context(request); ip, device = request_meta(request)
    return service.review(db, expense_id=expense_id, approved=True, payload=payload, business_id=business_id, business_user_id=business_user_id, ip_address=ip, device_info=device)

@router.post("/{expense_id}/reject", response_model=APIResponse[ExpenseRead])
def reject_expense(expense_id: int, payload: ExpenseReviewRequest, request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, _ = business_context(request); ip, device = request_meta(request)
    return service.review(db, expense_id=expense_id, approved=False, payload=payload, business_id=business_id, business_user_id=business_user_id, ip_address=ip, device_info=device)

@router.post("/{expense_id}/pay", response_model=APIResponse[ExpenseRead])
def pay_expense(expense_id: int, payload: ExpensePayRequest, request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, _ = business_context(request); ip, device = request_meta(request)
    return service.pay(db, expense_id=expense_id, payload=payload, business_id=business_id, business_user_id=business_user_id, ip_address=ip, device_info=device)

@router.delete("/{expense_id}", response_model=APIResponse[None])
def delete_expense(expense_id: int, request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, _ = business_context(request); ip, device = request_meta(request)
    return service.delete(db, expense_id=expense_id, business_id=business_id, business_user_id=business_user_id, ip_address=ip, device_info=device)
