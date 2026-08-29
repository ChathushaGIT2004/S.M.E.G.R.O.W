from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.business_user import BusinessUser
from app.models.user import User


class EmployeeRepository:
    def get_user_by_email(self, db: Session, email: str) -> User | None:
        return db.scalar(select(User).where(func.lower(User.email) == email.lower()))

    def get_user_by_id(self, db: Session, user_id: int) -> User | None:
        return db.get(User, user_id)

    def create_user(self, db: Session, **values) -> User:
        entity = User(**values)
        db.add(entity)
        db.flush()
        return entity

    def membership_for_user(
        self,
        db: Session,
        *,
        business_id: int,
        user_id: int,
    ) -> BusinessUser | None:
        return db.scalar(
            select(BusinessUser).where(
                BusinessUser.business_id == business_id,
                BusinessUser.user_id == user_id,
            )
        )

    def get_employee(
        self,
        db: Session,
        *,
        business_id: int,
        business_user_id: int,
    ) -> BusinessUser | None:
        return db.scalar(
            select(BusinessUser).where(
                BusinessUser.business_id == business_id,
                BusinessUser.business_user_id == business_user_id,
                func.upper(BusinessUser.role) == "EMPLOYEE",
            )
        )

    def list_employees(
        self,
        db: Session,
        *,
        business_id: int,
        skip: int,
        limit: int,
        status: str | None,
        employment_type: str | None,
        permission_profile: str | None,
        search: str | None,
    ) -> list[tuple[BusinessUser, User]]:
        stmt = (
            select(BusinessUser, User)
            .join(User, User.user_id == BusinessUser.user_id)
            .where(
                BusinessUser.business_id == business_id,
                func.upper(BusinessUser.role) == "EMPLOYEE",
            )
        )
        if status:
            stmt = stmt.where(func.upper(BusinessUser.status) == status.upper())
        if employment_type:
            stmt = stmt.where(
                func.upper(BusinessUser.employment_type) == employment_type.upper()
            )
        if permission_profile:
            stmt = stmt.where(
                func.upper(BusinessUser.permission_profile) == permission_profile.upper()
            )
        if search:
            q = f"%{search.strip().lower()}%"
            stmt = stmt.where(
                func.lower(User.name).like(q)
                | func.lower(User.email).like(q)
            )
        stmt = stmt.order_by(BusinessUser.business_user_id.desc()).offset(skip).limit(limit)
        return list(db.execute(stmt).all())

    def count_employees(
        self,
        db: Session,
        *,
        business_id: int,
        status: str | None,
        employment_type: str | None,
        permission_profile: str | None,
        search: str | None,
    ) -> int:
        stmt = (
            select(func.count())
            .select_from(BusinessUser)
            .join(User, User.user_id == BusinessUser.user_id)
            .where(
                BusinessUser.business_id == business_id,
                func.upper(BusinessUser.role) == "EMPLOYEE",
            )
        )
        if status:
            stmt = stmt.where(func.upper(BusinessUser.status) == status.upper())
        if employment_type:
            stmt = stmt.where(
                func.upper(BusinessUser.employment_type) == employment_type.upper()
            )
        if permission_profile:
            stmt = stmt.where(
                func.upper(BusinessUser.permission_profile) == permission_profile.upper()
            )
        if search:
            q = f"%{search.strip().lower()}%"
            stmt = stmt.where(
                func.lower(User.name).like(q)
                | func.lower(User.email).like(q)
            )
        return int(db.scalar(stmt) or 0)

    def employee_user(self, db: Session, employee: BusinessUser) -> User | None:
        return db.get(User, employee.user_id)


repository = EmployeeRepository()
