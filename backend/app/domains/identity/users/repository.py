from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.user import User
from app.domains.identity.users.schema import UserCreate, UserUpdate


class UserRepository:
    def create(self, db: Session, payload: UserCreate) -> User:
        entity = User(**payload.model_dump())
        db.add(entity)
        db.commit()
        db.refresh(entity)
        return entity

    def get_by_id(self, db: Session, entity_id: int) -> User | None:
        return db.get(User, entity_id)

    def get_by_email(self, db: Session, email: str) -> User | None:
        normalized = (email or "").strip().lower()
        if not normalized:
            return None
        return db.scalar(
            select(User).where(func.lower(User.email) == normalized)
        )

    def get_by_nic(self, db: Session, nic: str | None) -> User | None:
        normalized = (nic or "").strip()
        if not normalized:
            return None
        return db.scalar(
            select(User).where(User.nic == normalized)
        )

    def list(self, db: Session, offset: int = 0, limit: int = 100) -> list[User]:
        statement = select(User).offset(offset).limit(limit)
        return list(db.scalars(statement).all())

    def update(self, db: Session, entity: User, payload: UserUpdate) -> User:
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(entity, field, value)
        db.commit()
        db.refresh(entity)
        return entity

    def delete(self, db: Session, entity: User) -> None:
        db.delete(entity)
        db.commit()


repository = UserRepository()
