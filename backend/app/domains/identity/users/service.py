from sqlalchemy.orm import Session

from app.domains.identity.users.repository import repository
from app.domains.identity.users.schema import UserCreate, UserUpdate
from app.models.user import User


class UserService:
    def create(self, db: Session, payload: UserCreate) -> User:
        normalized_email = payload.email.strip().lower()
        normalized_name = payload.name.strip()
        normalized_nic = payload.nic.strip() if payload.nic else None

        if not normalized_name:
            raise ValueError("Full name is required.")
        if not normalized_email:
            raise ValueError("Email address is required.")

        if repository.get_by_email(db, normalized_email) is not None:
            raise ValueError("An account already exists with this email address. Sign in instead or use another email.")

        if normalized_nic and repository.get_by_nic(db, normalized_nic) is not None:
            raise ValueError("An account already exists with this NIC. Use the existing account or check the NIC value.")

        clean_payload = payload.model_copy(
            update={
                "name": normalized_name,
                "email": normalized_email,
                "nic": normalized_nic,
            }
        )
        return repository.create(db, clean_payload)

    def get(self, db: Session, entity_id: int) -> User:
        entity = repository.get_by_id(db, entity_id)
        if entity is None:
            raise ValueError("User not found")
        return entity

    def list(self, db: Session, offset: int = 0, limit: int = 100) -> list[User]:
        return repository.list(db, offset, limit)

    def update(self, db: Session, entity_id: int, payload: UserUpdate) -> User:
        entity = self.get(db, entity_id)
        return repository.update(db, entity, payload)

    def delete(self, db: Session, entity_id: int) -> None:
        entity = self.get(db, entity_id)
        repository.delete(db, entity)


service = UserService()
