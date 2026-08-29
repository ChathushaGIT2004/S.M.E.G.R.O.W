from datetime import datetime, time, timezone
from fastapi import HTTPException
from sqlalchemy.orm import Session
from app.core.api_response import APIResponse
from app.models.customer import CustomerInteraction
from app.core.activity import write_activity
from .repository import repository
from .schema import FeedbackCreate, FeedbackListRead, FeedbackRead


class FeedbackService:
    @staticmethod
    def _read(e: CustomerInteraction) -> FeedbackRead:
        data = dict(e.interaction_data or {})
        submitted = data.get("submitted_date")
        if submitted:
            from datetime import date
            submitted_date = date.fromisoformat(str(submitted))
        else:
            submitted_date = e.interaction_at.date()
        return FeedbackRead(
            feedback_id=e.interaction_id,
            sales_document_id=e.sales_document_id,
            rating=int(data.get("rating") or 0),
            comment=data.get("comment") if "comment" in data else e.notes,
            submitted_date=submitted_date,
        )

    def _get(self, db, *, feedback_id, business_id):
        e = repository.get_for_business(db, feedback_id=feedback_id, business_id=business_id)
        if e is None: raise HTTPException(status_code=404, detail="Feedback not found.")
        return e

    def create(self, db: Session, *, payload: FeedbackCreate, business_id: int, business_user_id: int, ip_address=None, device_info=None) -> APIResponse:
        doc = repository.sales_for_business(db, document_id=payload.sales_document_id, business_id=business_id)
        if doc is None: raise HTTPException(status_code=400, detail="Sales document does not belong to the active business.")
        at = datetime.combine(payload.submitted_date, time.min).replace(tzinfo=timezone.utc)
        e = CustomerInteraction(
            business_id=business_id, customer_id=doc.customer_id, interaction_type="FEEDBACK",
            subject="Customer feedback", notes=payload.comment, sales_document_id=doc.document_id,
            interaction_at=at, interaction_data={"rating": payload.rating, "comment": payload.comment, "submitted_date": payload.submitted_date.isoformat()},
            created_by=business_user_id,
        )
        db.add(e); db.flush()
        write_activity(db, business_id=business_id, business_user_id=business_user_id, module_type="FEEDBACK", action_type="FEEDBACK_CREATE", description="Customer feedback recorded.", entity_id=e.interaction_id, new_value={"sales_document_id": e.sales_document_id, "rating": payload.rating}, ip_address=ip_address, device_info=device_info)
        db.commit(); db.refresh(e)
        return APIResponse(success=True, message="Feedback created successfully.", data=self._read(e), error=None)

    def get(self, db, *, feedback_id, business_id):
        return APIResponse(success=True, message="Feedback retrieved successfully.", data=self._read(self._get(db, feedback_id=feedback_id, business_id=business_id)), error=None)

    def list(self, db, *, business_id, skip, limit, rating, document_id):
        items = repository.list_for_business(db, business_id=business_id, skip=skip, limit=limit, rating=rating, document_id=document_id)
        total = repository.count_for_business(db, business_id=business_id, rating=rating, document_id=document_id)
        return APIResponse(success=True, message="Feedback retrieved successfully.", data=FeedbackListRead(items=[self._read(x) for x in items], total=total, skip=skip, limit=limit), error=None)

    def update(self, db, *, feedback_id, payload, business_id, business_user_id, ip_address=None, device_info=None):
        e = self._get(db, feedback_id=feedback_id, business_id=business_id); data = payload.model_dump(exclude_unset=True)
        meta = dict(e.interaction_data or {})
        if "rating" in data: meta["rating"] = data["rating"]
        if "comment" in data: meta["comment"] = data["comment"]; e.notes = data["comment"]
        if data.get("submitted_date") is not None:
            meta["submitted_date"] = data["submitted_date"].isoformat()
            e.interaction_at = datetime.combine(data["submitted_date"], time.min).replace(tzinfo=timezone.utc)
        e.interaction_data = meta
        write_activity(db, business_id=business_id, business_user_id=business_user_id, module_type="FEEDBACK", action_type="FEEDBACK_UPDATE", description="Feedback corrected.", entity_id=e.interaction_id, new_value={k:(v.isoformat() if hasattr(v,'isoformat') else v) for k,v in data.items()}, ip_address=ip_address, device_info=device_info)
        db.commit(); db.refresh(e)
        return APIResponse(success=True, message="Feedback updated successfully.", data=self._read(e), error=None)

    def delete(self, db, *, feedback_id, business_id, business_user_id, ip_address=None, device_info=None):
        e = self._get(db, feedback_id=feedback_id, business_id=business_id)
        write_activity(db, business_id=business_id, business_user_id=business_user_id, module_type="FEEDBACK", action_type="FEEDBACK_DELETE", description="Erroneous feedback deleted.", entity_id=e.interaction_id, ip_address=ip_address, device_info=device_info)
        db.delete(e); db.commit()
        return APIResponse(success=True, message="Feedback deleted successfully.", data=None, error=None)


service = FeedbackService()
