from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.models.customer import CustomerInteraction, CustomerSegment, CustomerSegmentMember
from .repository import repository
from .schema import InteractionCreate, InteractionRead, InteractionUpdate, SegmentCreate, SegmentRead, SegmentUpdate


class CRMService:
    def create_interaction(self, db: Session, *, business_id: int, business_user_id: int, payload: InteractionCreate):
        if not repository.customer(db, business_id, payload.customer_id):
            raise HTTPException(status_code=404, detail="Customer not found.")
        row = CustomerInteraction(
            business_id=business_id,
            customer_id=payload.customer_id,
            interaction_type=payload.interaction_type.upper(),
            subject=payload.subject,
            notes=payload.notes,
            sales_document_id=payload.sales_document_id,
            created_by=business_user_id,
        )
        if payload.interaction_at is not None:
            row.interaction_at = payload.interaction_at
        db.add(row); db.commit(); db.refresh(row)
        return APIResponse(success=True, message="Customer interaction recorded.", data=InteractionRead.model_validate(row), error=None)

    def list_interactions(self, db: Session, *, business_id: int, customer_id: int | None = None):
        rows = repository.interactions(db, business_id, customer_id)
        return APIResponse(success=True, message="Customer interactions retrieved.", data=[InteractionRead.model_validate(x) for x in rows], error=None)

    def update_interaction(self, db: Session, *, business_id: int, interaction_id: int, payload: InteractionUpdate):
        row = repository.interaction(db, business_id, interaction_id)
        if not row:
            raise HTTPException(status_code=404, detail="Interaction not found.")
        for k, v in payload.model_dump(exclude_unset=True).items():
            if k == "interaction_type" and v:
                v = v.upper()
            setattr(row, k, v)
        db.commit(); db.refresh(row)
        return APIResponse(success=True, message="Interaction updated.", data=InteractionRead.model_validate(row), error=None)

    def delete_interaction(self, db: Session, *, business_id: int, interaction_id: int):
        row = repository.interaction(db, business_id, interaction_id)
        if not row:
            raise HTTPException(status_code=404, detail="Interaction not found.")
        db.delete(row); db.commit()
        return APIResponse(success=True, message="Interaction deleted.", data=None, error=None)

    def create_segment(self, db: Session, *, business_id: int, business_user_id: int, payload: SegmentCreate):
        row = CustomerSegment(business_id=business_id, name=payload.name, description=payload.description, status="ACTIVE", created_by=business_user_id, updated_by=business_user_id)
        db.add(row); db.commit(); db.refresh(row)
        return APIResponse(success=True, message="Customer segment created.", data=SegmentRead.model_validate(row), error=None)

    def list_segments(self, db: Session, *, business_id: int):
        return APIResponse(success=True, message="Customer segments retrieved.", data=[SegmentRead.model_validate(x) for x in repository.segments(db, business_id)], error=None)

    def update_segment(self, db: Session, *, business_id: int, segment_id: int, business_user_id: int, payload: SegmentUpdate):
        row = repository.segment(db, business_id, segment_id)
        if not row:
            raise HTTPException(status_code=404, detail="Segment not found.")
        for k, v in payload.model_dump(exclude_unset=True).items():
            if k == "status" and v:
                v = v.upper()
            setattr(row, k, v)
        row.updated_by = business_user_id
        db.commit(); db.refresh(row)
        return APIResponse(success=True, message="Customer segment updated.", data=SegmentRead.model_validate(row), error=None)

    def add_member(self, db: Session, *, business_id: int, segment_id: int, customer_id: int, business_user_id: int):
        if not repository.segment(db, business_id, segment_id):
            raise HTTPException(status_code=404, detail="Segment not found.")
        if not repository.customer(db, business_id, customer_id):
            raise HTTPException(status_code=404, detail="Customer not found.")
        existing = repository.membership(db, business_id, segment_id, customer_id)
        if existing:
            return APIResponse(success=True, message="Customer is already in the segment.", data={"membership_id": existing.membership_id}, error=None)
        row = CustomerSegmentMember(business_id=business_id, segment_id=segment_id, customer_id=customer_id, created_by=business_user_id)
        db.add(row); db.commit(); db.refresh(row)
        return APIResponse(success=True, message="Customer added to segment.", data={"membership_id": row.membership_id}, error=None)

    def remove_member(self, db: Session, *, business_id: int, segment_id: int, customer_id: int):
        row = repository.membership(db, business_id, segment_id, customer_id)
        if not row:
            raise HTTPException(status_code=404, detail="Segment membership not found.")
        db.delete(row); db.commit()
        return APIResponse(success=True, message="Customer removed from segment.", data=None, error=None)

    def segment_members(self, db: Session, *, business_id: int, segment_id: int):
        if not repository.segment(db, business_id, segment_id):
            raise HTTPException(status_code=404, detail="Segment not found.")
        rows = repository.members(db, business_id, segment_id)
        return APIResponse(success=True, message="Segment members retrieved.", data=[{"membership_id": x.membership_id, "customer_id": x.customer_id} for x in rows], error=None)


service = CRMService()
