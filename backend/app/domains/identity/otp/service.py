from sqlalchemy.orm import Session
from app.domains.identity.otp.repository import repository
from app.domains.identity.otp.schema import OTPVerificationCreate, OTPVerificationUpdate
from app.models.otp_verification import OTPVerification

class OTPVerificationService:
    def create(self, db: Session, payload: OTPVerificationCreate) -> OTPVerification:
        return repository.create(db, payload)

    def get(self, db: Session, entity_id: int) -> OTPVerification:
        entity = repository.get_by_id(db, entity_id)
        if entity is None:
            raise ValueError("OTPVerification not found")
        return entity

    def list(self, db: Session, offset: int = 0, limit: int = 100) -> list[OTPVerification]:
        return repository.list(db, offset, limit)

    def update(self, db: Session, entity_id: int, payload: OTPVerificationUpdate) -> OTPVerification:
        entity = self.get(db, entity_id)
        return repository.update(db, entity, payload)

    def delete(self, db: Session, entity_id: int) -> None:
        entity = self.get(db, entity_id)
        repository.delete(db, entity)

service = OTPVerificationService()
