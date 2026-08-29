from sqlalchemy.orm import Session

from app.models.business_user import BusinessUser
from app.domains.business.memberships.repository import repository
from app.domains.business.memberships.schema import BusinessUserCreate, BusinessUserUpdate


class BusinessUserService:
    def create(self, db: Session, payload: BusinessUserCreate, *, business_id: int) -> BusinessUser:
        if payload.business_id != business_id:
            raise ValueError("business_id must match the active business session.")
        return repository.create(db, payload)

    def get(self, db: Session, entity_id: int, *, business_id: int) -> BusinessUser:
        entity = repository.get_by_id(db, entity_id, business_id=business_id)
        if entity is None:
            raise ValueError("BusinessUser not found")
        return entity

    def list(self, db: Session, *, business_id: int, offset: int = 0, limit: int = 100) -> list[BusinessUser]:
        return repository.list(db, business_id=business_id, offset=offset, limit=limit)

    def update(self, db: Session, entity_id: int, payload: BusinessUserUpdate, *, business_id: int) -> BusinessUser:
        entity = self.get(db, entity_id, business_id=business_id)
        return repository.update(db, entity, payload)

    def delete(self, db: Session, entity_id: int, *, business_id: int) -> None:
        entity = self.get(db, entity_id, business_id=business_id)
        repository.delete(db, entity)


service = BusinessUserService()
