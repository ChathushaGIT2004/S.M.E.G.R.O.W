from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.models.customer import CustomerInteraction
from app.models.sales_document import SalesDocument


class FeedbackRepository:
    def sales_for_business(self, db: Session, *, document_id: int, business_id: int) -> SalesDocument | None:
        return db.scalar(select(SalesDocument).where(SalesDocument.document_id == document_id, SalesDocument.business_id == business_id))

    def get_for_business(self, db: Session, *, feedback_id: int, business_id: int) -> CustomerInteraction | None:
        return db.scalar(select(CustomerInteraction).where(
            CustomerInteraction.interaction_id == feedback_id,
            CustomerInteraction.business_id == business_id,
            CustomerInteraction.interaction_type == "FEEDBACK",
        ))

    def list_for_business(self, db: Session, *, business_id: int, skip: int, limit: int, rating: int | None, document_id: int | None) -> list[CustomerInteraction]:
        stmt = select(CustomerInteraction).where(CustomerInteraction.business_id == business_id, CustomerInteraction.interaction_type == "FEEDBACK")
        if document_id is not None: stmt = stmt.where(CustomerInteraction.sales_document_id == document_id)
        items = list(db.scalars(stmt.order_by(CustomerInteraction.interaction_id.desc())).all())
        if rating is not None: items = [x for x in items if int((x.interaction_data or {}).get("rating") or 0) == rating]
        return items[skip:skip+limit]

    def count_for_business(self, db: Session, *, business_id: int, rating: int | None, document_id: int | None) -> int:
        return len(self.list_for_business(db, business_id=business_id, skip=0, limit=10**9, rating=rating, document_id=document_id))


repository = FeedbackRepository()
