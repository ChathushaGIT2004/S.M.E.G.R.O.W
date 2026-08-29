from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.inventory import Inventory


class InventoryRepository:

    def create(self, db: Session, entity: Inventory) -> Inventory:
        db.add(entity)
        db.flush()
        db.refresh(entity)
        return entity


    def get_by_id_for_business(
        self,
        db: Session,
        *,
        inventory_id: int,
        business_id: int,
    ) -> Inventory | None:

        return db.scalar(
            select(Inventory).where(
                Inventory.inventory_id == inventory_id,
                Inventory.business_id == business_id,
            )
        )


    def get_by_serial_for_business(
        self,
        db: Session,
        *,
        business_id: int,
        serial_number: str,
        exclude_inventory_id: int | None = None,
    ) -> Inventory | None:

        statement = select(Inventory).where(
            Inventory.business_id == business_id,
            Inventory.serial_number == serial_number,
        )

        if exclude_inventory_id is not None:
            statement = statement.where(
                Inventory.inventory_id != exclude_inventory_id
            )

        return db.scalar(statement)


    def list_by_business(
        self,
        db: Session,
        *,
        business_id: int,
        skip: int = 0,
        limit: int = 100,
        search: str | None = None,
        inventory_type: str | None = None,
        status: str | None = None,
    ) -> list[Inventory]:

        statement = select(Inventory).where(
            Inventory.business_id == business_id
        )

        if search:
            value = f"%{search.strip()}%"

            statement = statement.where(
                or_(
                    Inventory.name.ilike(value),
                    Inventory.serial_number.ilike(value),
                )
            )

        if inventory_type:
            statement = statement.where(
                Inventory.inventory_type == inventory_type.upper()
            )

        if status:
            statement = statement.where(
                Inventory.status == status.upper()
            )

        statement = (
            statement
            .order_by(Inventory.inventory_id.desc())
            .offset(skip)
            .limit(limit)
        )

        return list(db.scalars(statement).all())


    def count_by_business(
        self,
        db: Session,
        *,
        business_id: int,
        search: str | None = None,
        inventory_type: str | None = None,
        status: str | None = None,
    ) -> int:

        statement = (
            select(func.count())
            .select_from(Inventory)
            .where(Inventory.business_id == business_id)
        )

        if search:
            value = f"%{search.strip()}%"

            statement = statement.where(
                or_(
                    Inventory.name.ilike(value),
                    Inventory.serial_number.ilike(value),
                )
            )

        if inventory_type:
            statement = statement.where(
                Inventory.inventory_type == inventory_type.upper()
            )

        if status:
            statement = statement.where(
                Inventory.status == status.upper()
            )

        return int(db.scalar(statement) or 0)


    def update(self, db: Session, entity: Inventory) -> Inventory:
        db.flush()
        db.refresh(entity)
        return entity


    def delete(self, db: Session, entity: Inventory) -> None:
        db.delete(entity)
        db.flush()


repository = InventoryRepository()
