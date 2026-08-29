from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.customer import Customer, CustomerInteraction, CustomerSegment, CustomerSegmentMember


class CRMRepository:
    def customer(self, db: Session, business_id: int, customer_id: int):
        return db.scalar(select(Customer).where(Customer.business_id == business_id, Customer.customer_id == customer_id))

    def interaction(self, db: Session, business_id: int, interaction_id: int):
        return db.scalar(select(CustomerInteraction).where(CustomerInteraction.business_id == business_id, CustomerInteraction.interaction_id == interaction_id))

    def interactions(self, db: Session, business_id: int, customer_id: int | None = None):
        stmt = select(CustomerInteraction).where(CustomerInteraction.business_id == business_id)
        if customer_id is not None:
            stmt = stmt.where(CustomerInteraction.customer_id == customer_id)
        return list(db.scalars(stmt.order_by(CustomerInteraction.interaction_at.desc())).all())

    def segment(self, db: Session, business_id: int, segment_id: int):
        return db.scalar(select(CustomerSegment).where(CustomerSegment.business_id == business_id, CustomerSegment.segment_id == segment_id))

    def segments(self, db: Session, business_id: int):
        return list(db.scalars(select(CustomerSegment).where(CustomerSegment.business_id == business_id).order_by(CustomerSegment.name)).all())

    def membership(self, db: Session, business_id: int, segment_id: int, customer_id: int):
        return db.scalar(select(CustomerSegmentMember).where(
            CustomerSegmentMember.business_id == business_id,
            CustomerSegmentMember.segment_id == segment_id,
            CustomerSegmentMember.customer_id == customer_id,
        ))

    def members(self, db: Session, business_id: int, segment_id: int):
        return list(db.scalars(select(CustomerSegmentMember).where(
            CustomerSegmentMember.business_id == business_id,
            CustomerSegmentMember.segment_id == segment_id,
        )).all())


repository = CRMRepository()
