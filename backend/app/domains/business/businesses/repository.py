from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.business import Business
from app.models.business_user import BusinessUser


class BusinessRepository:
    def get_by_id(self, db: Session, business_id: int) -> Business | None:
        return db.get(Business, business_id)

    def get_by_registration_no(self, db: Session, registration_no: str) -> Business | None:
        return db.scalar(select(Business).where(Business.registration_no == registration_no))

    def create_business(self, db: Session, business: Business) -> Business:
        db.add(business); db.flush(); db.refresh(business); return business

    def create_business_user(self, db: Session, business_user: BusinessUser) -> BusinessUser:
        db.add(business_user); db.flush(); db.refresh(business_user); return business_user

    def list_for_user(self, db: Session, user_id: int):
        return list(db.scalars(
            select(Business)
            .join(BusinessUser, BusinessUser.business_id == Business.business_id)
            .where(BusinessUser.user_id == user_id, BusinessUser.status == "ACTIVE")
            .order_by(Business.name)
        ).all())


repository = BusinessRepository()
