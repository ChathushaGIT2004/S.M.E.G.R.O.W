from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.core.session import get_db
from app.core.business_context import business_context
from app.domains.crm.core.schema import InteractionCreate, InteractionRead, InteractionUpdate, SegmentCreate, SegmentMemberCreate, SegmentRead, SegmentUpdate
from app.domains.crm.core.service import service

router = APIRouter(prefix="/crm", tags=["CRM"])


@router.post("/interactions", response_model=APIResponse[InteractionRead])
def create_interaction(payload: InteractionCreate, request: Request, db: Session = Depends(get_db)):
    b, u, _ = business_context(request)
    return service.create_interaction(db, business_id=b, business_user_id=u, payload=payload)


@router.get("/interactions", response_model=APIResponse[list[InteractionRead]])
def list_interactions(request: Request, customer_id: int | None = None, db: Session = Depends(get_db)):
    b, _, _ = business_context(request)
    return service.list_interactions(db, business_id=b, customer_id=customer_id)


@router.patch("/interactions/{interaction_id}", response_model=APIResponse[InteractionRead])
def update_interaction(interaction_id: int, payload: InteractionUpdate, request: Request, db: Session = Depends(get_db)):
    b, _, _ = business_context(request)
    return service.update_interaction(db, business_id=b, interaction_id=interaction_id, payload=payload)


@router.delete("/interactions/{interaction_id}", response_model=APIResponse[None])
def delete_interaction(interaction_id: int, request: Request, db: Session = Depends(get_db)):
    b, _, _ = business_context(request)
    return service.delete_interaction(db, business_id=b, interaction_id=interaction_id)


@router.post("/segments", response_model=APIResponse[SegmentRead])
def create_segment(payload: SegmentCreate, request: Request, db: Session = Depends(get_db)):
    b, u, _ = business_context(request)
    return service.create_segment(db, business_id=b, business_user_id=u, payload=payload)


@router.get("/segments", response_model=APIResponse[list[SegmentRead]])
def list_segments(request: Request, db: Session = Depends(get_db)):
    b, _, _ = business_context(request)
    return service.list_segments(db, business_id=b)


@router.patch("/segments/{segment_id}", response_model=APIResponse[SegmentRead])
def update_segment(segment_id: int, payload: SegmentUpdate, request: Request, db: Session = Depends(get_db)):
    b, u, _ = business_context(request)
    return service.update_segment(db, business_id=b, segment_id=segment_id, business_user_id=u, payload=payload)


@router.post("/segments/{segment_id}/members", response_model=APIResponse[dict])
def add_segment_member(segment_id: int, payload: SegmentMemberCreate, request: Request, db: Session = Depends(get_db)):
    b, u, _ = business_context(request)
    return service.add_member(db, business_id=b, segment_id=segment_id, customer_id=payload.customer_id, business_user_id=u)


@router.get("/segments/{segment_id}/members", response_model=APIResponse[list[dict]])
def list_segment_members(segment_id: int, request: Request, db: Session = Depends(get_db)):
    b, _, _ = business_context(request)
    return service.segment_members(db, business_id=b, segment_id=segment_id)


@router.delete("/segments/{segment_id}/members/{customer_id}", response_model=APIResponse[None])
def remove_segment_member(segment_id: int, customer_id: int, request: Request, db: Session = Depends(get_db)):
    b, _, _ = business_context(request)
    return service.remove_member(db, business_id=b, segment_id=segment_id, customer_id=customer_id)
