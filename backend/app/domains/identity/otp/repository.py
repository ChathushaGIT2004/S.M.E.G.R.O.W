from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models.otp_verification import OTPVerification
from app.domains.identity.otp.schema import OTPVerificationCreate, OTPVerificationUpdate

class OTPVerificationRepository:
    def create(self, db: Session, payload: OTPVerificationCreate) -> OTPVerification:
        entity = OTPVerification(**payload.model_dump())
        db.add(entity)
        db.commit()
        db.refresh(entity)
        return entity

    def get_by_id(self, db: Session, entity_id: int) -> OTPVerification | None:
        return db.get(OTPVerification, entity_id)

    def list(self, db: Session, offset: int = 0, limit: int = 100) -> list[OTPVerification]:
        statement = select(OTPVerification).offset(offset).limit(limit)
        return list(db.scalars(statement).all())

    def update(self, db: Session, entity: OTPVerification, payload: OTPVerificationUpdate) -> OTPVerification:
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(entity, field, value)
        db.commit()
        db.refresh(entity)
        return entity

    def delete(self, db: Session, entity: OTPVerification) -> None:
        db.delete(entity)
        db.commit()

repository = OTPVerificationRepository()
