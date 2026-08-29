from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.business_user import BusinessUser
from app.domains.business.memberships.schema import BusinessUserCreate, BusinessUserUpdate


class BusinessUserRepository:
    def create(self, db: Session, payload: BusinessUserCreate) -> BusinessUser:
        entity = BusinessUser(**payload.model_dump())
        db.add(entity)
        db.commit()
        db.refresh(entity)
        return entity

    def get_by_id(self, db: Session, entity_id: int, *, business_id: int) -> BusinessUser | None:
        return db.scalar(
            select(BusinessUser).where(
                BusinessUser.business_user_id == entity_id,
                BusinessUser.business_id == business_id,
            )
        )

    def list(self, db: Session, *, business_id: int, offset: int = 0, limit: int = 100) -> list[BusinessUser]:
        statement = (
            select(BusinessUser)
            .where(BusinessUser.business_id == business_id)
            .order_by(BusinessUser.business_user_id.asc())
            .offset(offset)
            .limit(limit)
        )
        return list(db.scalars(statement).all())

    def update(self, db: Session, entity: BusinessUser, payload: BusinessUserUpdate) -> BusinessUser:
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(entity, field, value)
        db.commit(); db.refresh(entity)
        return entity

    def delete(self, db: Session, entity: BusinessUser) -> None:
        db.delete(entity); db.commit()


repository = BusinessUserRepository()
