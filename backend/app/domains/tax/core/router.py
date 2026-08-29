from datetime import date
from typing import Any, Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.core.session import get_db
from app.models.tax import TaxUpdateCandidate
from app.core.business_context import business_context
from app.domains.tax.core.schema import (
    CalculateTaxRequest, CandidateApproval, CandidateReject, EligibilityRequest,
    RegistrationCreate, TaxPaymentPayRequest,
)
from app.domains.tax.core.service import service
from app.domains.tax.core.updater import update_service

router = APIRouter(tags=["Tax"])

# Tax master definitions are shared system data. Middleware/RBAC controls who may mutate them.
@router.post("/taxes", response_model=APIResponse[dict[str, Any]])
def create_tax(payload: dict[str, Any] = Body(...), db: Session = Depends(get_db)):
    return service.create_tax(db, payload)

@router.get("/taxes", response_model=APIResponse[list[dict[str, Any]]])
def list_taxes(skip: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=500), db: Session = Depends(get_db)):
    return service.list_taxes(db, skip, limit)

@router.get("/taxes/{tax_id}", response_model=APIResponse[dict[str, Any]])
def get_tax(tax_id: int, db: Session = Depends(get_db)):
    return service.get_tax_by_id(db, tax_id)

@router.put("/taxes/{tax_id}", response_model=APIResponse[dict[str, Any]])
def update_tax(tax_id: int, payload: dict[str, Any] = Body(...), db: Session = Depends(get_db)):
    return service.update_tax(db, tax_id, payload)

@router.delete("/taxes/{tax_id}", response_model=APIResponse[dict[str, Any]])
def delete_tax(tax_id: int, db: Session = Depends(get_db)):
    return service.delete_tax(db, tax_id)

# Business tax liabilities are always scoped to the authenticated selected business.
@router.post("/tax-payment-records", response_model=APIResponse[dict[str, Any]])
def create_tax_payment_record(payload: dict[str, Any], request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, _ = business_context(request)
    clean = dict(payload)
    clean["business_id"] = business_id
    clean.setdefault("created_by", business_user_id)
    clean.setdefault("updated_by", business_user_id)
    clean.pop("paid_transaction_id", None)
    return service.create_payment(db, clean)

@router.get("/tax-payment-records", response_model=APIResponse[list[dict[str, Any]]])
def list_tax_payment_records(request: Request, skip: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=500), db: Session = Depends(get_db)):
    business_id, _, _ = business_context(request)
    return service.list_payments(db, skip, limit, business_id)

@router.get("/tax-payment-records/{record_id}", response_model=APIResponse[dict[str, Any]])
def get_tax_payment_record(record_id: int, request: Request, db: Session = Depends(get_db)):
    business_id, _, _ = business_context(request)
    return service.get_payment(db, record_id, business_id)

@router.put("/tax-payment-records/{record_id}", response_model=APIResponse[dict[str, Any]])
def update_tax_payment_record(record_id: int, payload: dict[str, Any], request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, _ = business_context(request)
    clean = dict(payload)
    # Financial settlement must go through /pay to keep Transaction + Accounting in sync.
    for key in ("record_id", "business_id", "amount_paid", "payment_date", "paid_transaction_id", "created_by"):
        clean.pop(key, None)
    clean["updated_by"] = business_user_id
    return service.update_payment(db, record_id, clean, business_id)

@router.delete("/tax-payment-records/{record_id}", response_model=APIResponse[dict[str, Any]])
def delete_tax_payment_record(record_id: int, request: Request, db: Session = Depends(get_db)):
    business_id, _, _ = business_context(request)
    row = service.repo.get_payment(db, record_id, business_id)
    if row and float(row.amount_paid or 0) > 0:
        raise HTTPException(400, "A tax liability with payment history cannot be deleted; reverse the payment instead.")
    return service.delete_payment(db, record_id, business_id)

@router.post("/tax-payment-records/{record_id}/pay", response_model=APIResponse[dict[str, Any]])
def pay_tax_payment_record(record_id: int, payload: TaxPaymentPayRequest, request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, _ = business_context(request)
    return service.pay_payment(db, record_id=record_id, business_id=business_id, business_user_id=business_user_id, **payload.model_dump())

# Tax engine - business-facing functions use session business, never caller-supplied tenant IDs.
@router.post("/tax-engine/seed")
def seed_tax_engine(request: Request, db: Session = Depends(get_db)):
    business_context(request)
    return {"success": True, "created": service.seed(db)}

@router.post("/tax-engine/registrations")
def register_tax(data: RegistrationCreate, request: Request, db: Session = Depends(get_db)):
    business_id, _, _ = business_context(request)
    return service.register(db, data.model_copy(update={"business_id": business_id}))

@router.get("/tax-engine/registrations")
def list_current_tax_registrations(request: Request, db: Session = Depends(get_db)):
    business_id, _, _ = business_context(request)
    return service.repo.list_registrations(db, business_id)

@router.get("/tax-engine/registrations/{business_id}")
def list_tax_registrations_compat(business_id: int, request: Request, db: Session = Depends(get_db)):
    active_business_id, _, _ = business_context(request)
    if business_id != active_business_id:
        raise HTTPException(403, "Requested business does not match the active business session.")
    return service.repo.list_registrations(db, active_business_id)

@router.post("/tax-engine/eligibility")
def tax_eligibility(data: EligibilityRequest, request: Request, db: Session = Depends(get_db)):
    business_id, _, _ = business_context(request)
    return service.eligibility(db, data.model_copy(update={"business_id": business_id}))

@router.post("/tax-engine/calculate")
def calculate_tax(data: CalculateTaxRequest, request: Request, db: Session = Depends(get_db)):
    business_id, _, _ = business_context(request)
    return service.calculate(db, data.model_copy(update={"business_id": business_id}))

@router.get("/tax-engine/summary/{tax_code}")
def current_tax_summary(tax_code: str, start_date: date, end_date: date, request: Request, db: Session = Depends(get_db)):
    business_id, _, _ = business_context(request)
    return service.summary(db, business_id, tax_code, start_date, end_date)

@router.get("/tax-engine/summary/{business_id}/{tax_code}")
def tax_summary_compat(business_id: int, tax_code: str, start_date: date, end_date: date, request: Request, db: Session = Depends(get_db)):
    active_business_id, _, _ = business_context(request)
    if business_id != active_business_id:
        raise HTTPException(403, "Requested business does not match the active business session.")
    return service.summary(db, active_business_id, tax_code, start_date, end_date)

# National rule maintenance. PermissionResolver maps POST seed/update operations to TAX_ENGINE_ADMIN.
@router.get("/tax-engine/updates/sources")
def tax_update_sources(request: Request, db: Session = Depends(get_db)):
    business_context(request); service.seed(db); return service.repo.sources(db)

@router.post("/tax-engine/updates/check")
def check_tax_updates(request: Request, db: Session = Depends(get_db)):
    business_context(request); service.seed(db); return update_service.check(db)

@router.get("/tax-engine/updates/candidates")
def tax_update_candidates(request: Request, status: Optional[str] = Query("PENDING_REVIEW"), db: Session = Depends(get_db)):
    business_context(request); return service.repo.candidates(db, status)

@router.post("/tax-engine/updates/candidates/{candidate_id}/approve")
def approve_tax_update(candidate_id: int, data: CandidateApproval, request: Request, db: Session = Depends(get_db)):
    _, business_user_id, _ = business_context(request)
    candidate = db.query(TaxUpdateCandidate).filter(TaxUpdateCandidate.candidate_id == candidate_id).first()
    if not candidate: raise HTTPException(404, "Candidate not found")
    return service.approve(db, candidate, data.model_copy(update={"reviewed_by": business_user_id}))

@router.post("/tax-engine/updates/candidates/{candidate_id}/reject")
def reject_tax_update(candidate_id: int, data: CandidateReject, request: Request, db: Session = Depends(get_db)):
    _, business_user_id, _ = business_context(request)
    candidate = db.query(TaxUpdateCandidate).filter(TaxUpdateCandidate.candidate_id == candidate_id).first()
    if not candidate: raise HTTPException(404, "Candidate not found")
    candidate.status = "REJECTED"; candidate.reviewed_by = business_user_id; candidate.review_notes = data.notes
    db.commit(); return {"candidate_id": candidate_id, "status": "REJECTED"}
