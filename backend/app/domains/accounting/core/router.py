from datetime import date

from fastapi import (
    APIRouter,
    Body,
    Depends,
    HTTPException,
    Query,
    Request,
)
from sqlalchemy.orm import Session

from app.core.session import get_db
from app.domains.accounting.core.narrative import journal_narrative_service
from app.domains.accounting.core.reports import report_service
from app.domains.accounting.core.schema import (
    AccountCreate,
    AccountResponse,
    AccountUpdate,
    AutoJournalRequest,
    BalanceSheetResponse,
    CashFlowStatementResponse,
    IncomeStatementResponse,
    JournalRejectRequest,
    JournalResponse,
    LedgerActivityResponse,
    ManualJournalCreate,
    TrialBalanceResponse,
)
from app.domains.accounting.core.service import accounting_service
from app.core.business_context import business_context


router = APIRouter(prefix="/accounting", tags=["Accounting"])


def ctx(request: Request):
    return business_context(request)


def assert_path_business(request: Request, business_id: int) -> tuple[int, int, str]:
    current = ctx(request)
    if current[0] != business_id:
        raise HTTPException(status_code=403, detail="Requested business does not match the active business session.")
    return current


@router.post("/chart-of-accounts/seed")
def seed_current_chart(request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, _ = ctx(request)
    created = accounting_service.ensure_default_chart(db, business_id, business_user_id)
    accounting_service.ensure_defaults(db, business_id=business_id, business_user_id=business_user_id)
    db.commit()
    return {"success": True, "business_id": business_id, "created_accounts": created}


# Compatibility with the existing accounting frontend.
@router.post("/chart-of-accounts/{business_id}/seed")
def seed_chart_of_accounts(business_id: int, request: Request, db: Session = Depends(get_db)):
    _, business_user_id, _ = assert_path_business(request, business_id)
    created = accounting_service.ensure_default_chart(db, business_id, business_user_id)
    accounting_service.ensure_defaults(db, business_id=business_id, business_user_id=business_user_id)
    db.commit()
    return {"success": True, "business_id": business_id, "created_accounts": created}


@router.get("/chart-of-accounts", response_model=list[AccountResponse])
def list_current_chart(request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, _ = ctx(request)
    accounting_service.ensure_defaults(db, business_id=business_id, business_user_id=business_user_id)
    db.commit()
    return [accounting_service.account_response(x) for x in accounting_service.list_accounts(db, business_id)]


@router.get("/chart-of-accounts/{business_id}", response_model=list[AccountResponse])
def list_chart_of_accounts(business_id: int, request: Request, db: Session = Depends(get_db)):
    _, business_user_id, _ = assert_path_business(request, business_id)
    accounting_service.ensure_defaults(db, business_id=business_id, business_user_id=business_user_id)
    db.commit()
    return [accounting_service.account_response(x) for x in accounting_service.list_accounts(db, business_id)]


@router.post("/chart-of-accounts/accounts", response_model=AccountResponse)
def create_account(data: AccountCreate, request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, _ = ctx(request)
    row = accounting_service.create_account(db, business_id=business_id, business_user_id=business_user_id, data=data.model_dump())
    return accounting_service.account_response(row)


@router.post("/chart-of-accounts/{business_id}/accounts", response_model=AccountResponse)
def create_account_compat(business_id: int, data: AccountCreate, request: Request, db: Session = Depends(get_db)):
    _, business_user_id, _ = assert_path_business(request, business_id)
    row = accounting_service.create_account(db, business_id=business_id, business_user_id=business_user_id, data=data.model_dump())
    return accounting_service.account_response(row)


@router.patch("/chart-of-accounts/accounts/{account_id}", response_model=AccountResponse)
def update_account(account_id: int, data: AccountUpdate, request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, _ = ctx(request)
    row = accounting_service.update_account(db, business_id=business_id, account_id=account_id, business_user_id=business_user_id, data=data.model_dump(exclude_unset=True))
    return accounting_service.account_response(row)


@router.patch("/chart-of-accounts/{business_id}/accounts/{account_id}", response_model=AccountResponse)
def update_account_compat(business_id: int, account_id: int, data: AccountUpdate, request: Request, db: Session = Depends(get_db)):
    _, business_user_id, _ = assert_path_business(request, business_id)
    row = accounting_service.update_account(db, business_id=business_id, account_id=account_id, business_user_id=business_user_id, data=data.model_dump(exclude_unset=True))
    return accounting_service.account_response(row)


@router.post("/journals/manual", response_model=JournalResponse)
def create_manual_journal(data: ManualJournalCreate, request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, _ = ctx(request)
    scoped = data.model_copy(update={"business_id": business_id, "created_by": business_user_id})
    return accounting_service.create_manual_journal(db, scoped)


@router.post("/journals/auto", response_model=JournalResponse)
def create_automatic_journal(data: AutoJournalRequest, request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, _ = ctx(request)
    scoped = data.model_copy(update={"business_id": business_id, "created_by": business_user_id})
    return accounting_service.auto_post(db, scoped)


@router.get("/journals/{journal_id}", response_model=JournalResponse)
def get_journal(journal_id: int, request: Request, db: Session = Depends(get_db)):
    business_id, _, _ = ctx(request)
    return accounting_service.get_journal_response(db, journal_id, business_id)


@router.get("/journals/{journal_id}/explain")
def explain_journal(journal_id: int, request: Request, db: Session = Depends(get_db)):
    business_id, _, _ = ctx(request)
    journal = accounting_service.get_journal_response(db, journal_id, business_id)
    return journal_narrative_service.explain(journal)


@router.post("/journals/{journal_id}/reverse", response_model=JournalResponse)
def reverse_journal(journal_id: int, request: Request, reason: str | None = None, db: Session = Depends(get_db)):
    business_id, business_user_id, _ = ctx(request)
    return accounting_service.reverse_journal(db, journal_id, business_user_id, reason, business_id)


@router.get("/inbox", response_model=list[JournalResponse])
def accounting_inbox(request: Request, skip: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=500), db: Session = Depends(get_db)):
    business_id, _, _ = ctx(request)
    return accounting_service.list_inbox(db, business_id=business_id, skip=skip, limit=limit)


@router.post("/inbox/{journal_id}/confirm", response_model=JournalResponse)
def confirm_journal(journal_id: int, request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, _ = ctx(request)
    return accounting_service.confirm_journal(db, business_id=business_id, journal_id=journal_id, business_user_id=business_user_id)


@router.post("/inbox/{journal_id}/reject", response_model=JournalResponse)
def reject_journal(journal_id: int, data: JournalRejectRequest, request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, _ = ctx(request)
    return accounting_service.reject_journal(db, business_id=business_id, journal_id=journal_id, business_user_id=business_user_id, reason=data.reason)


@router.get("/ledger/{account_code}", response_model=LedgerActivityResponse)
def current_ledger(account_code: str, request: Request, start_date: date | None = None, end_date: date | None = None, db: Session = Depends(get_db)):
    business_id, _, _ = ctx(request)
    return accounting_service.ledger_activity(db, business_id, account_code, start_date, end_date)


@router.get("/ledger/{business_id}/{account_code}", response_model=LedgerActivityResponse)
def get_ledger_activity(business_id: int, account_code: str, request: Request, start_date: date | None = None, end_date: date | None = None, db: Session = Depends(get_db)):
    assert_path_business(request, business_id)
    return accounting_service.ledger_activity(db, business_id, account_code, start_date, end_date)


@router.get("/trial-balance", response_model=TrialBalanceResponse)
def current_trial_balance(request: Request, as_of_date: date = Query(default_factory=date.today), db: Session = Depends(get_db)):
    business_id, _, _ = ctx(request)
    return accounting_service.trial_balance(db, business_id, as_of_date)


@router.get("/trial-balance/{business_id}", response_model=TrialBalanceResponse)
def trial_balance(business_id: int, request: Request, as_of_date: date = Query(default_factory=date.today), db: Session = Depends(get_db)):
    assert_path_business(request, business_id)
    return accounting_service.trial_balance(db, business_id, as_of_date)


@router.get("/reports/income-statement", response_model=IncomeStatementResponse)
def current_income_statement(request: Request, start_date: date, end_date: date, db: Session = Depends(get_db)):
    business_id, _, _ = ctx(request)
    return report_service.income_statement(db, business_id, start_date, end_date)


@router.get("/reports/{business_id}/income-statement", response_model=IncomeStatementResponse)
def income_statement(business_id: int, request: Request, start_date: date, end_date: date, db: Session = Depends(get_db)):
    assert_path_business(request, business_id)
    return report_service.income_statement(db, business_id, start_date, end_date)


@router.get("/reports/balance-sheet", response_model=BalanceSheetResponse)
def current_balance_sheet(request: Request, as_of_date: date, db: Session = Depends(get_db)):
    business_id, _, _ = ctx(request)
    return report_service.balance_sheet(db, business_id, as_of_date)


@router.get("/reports/{business_id}/balance-sheet", response_model=BalanceSheetResponse)
def balance_sheet(business_id: int, request: Request, as_of_date: date, db: Session = Depends(get_db)):
    assert_path_business(request, business_id)
    return report_service.balance_sheet(db, business_id, as_of_date)


@router.get("/reports/cash-flow", response_model=CashFlowStatementResponse)
def current_cash_flow(request: Request, start_date: date, end_date: date, db: Session = Depends(get_db)):
    business_id, _, _ = ctx(request)
    return report_service.cash_flow(db, business_id, start_date, end_date)


@router.get("/reports/{business_id}/cash-flow", response_model=CashFlowStatementResponse)
def cash_flow_statement(business_id: int, request: Request, start_date: date, end_date: date, db: Session = Depends(get_db)):
    assert_path_business(request, business_id)
    return report_service.cash_flow(db, business_id, start_date, end_date)


@router.post("/journal-interpretation")
def interpret_journal_text(request: Request, text: str = Body(..., embed=True)):
    # Legacy-compatible read-only endpoint. No ML service call and no database write.
    business_context(request)
    return journal_narrative_service.explain_text(text)
