from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.ai_insight import AIInsight
from app.models.inventory import Inventory


class AIInsightRepository:
    def get_for_business(
        self,
        db: Session,
        *,
        prediction_id: int,
        business_id: int,
    ) -> AIInsight | None:
        return db.scalar(
            select(AIInsight).where(
                AIInsight.prediction_id == prediction_id,
                AIInsight.business_id == business_id,
            )
        )

    def latest_for_business(
        self,
        db: Session,
        *,
        business_id: int,
        prediction_type: str,
        is_active: bool | None = True,
    ) -> AIInsight | None:
        stmt = (
            select(AIInsight)
            .where(
                AIInsight.business_id == business_id,
                AIInsight.prediction_type == prediction_type.upper(),
            )
            .order_by(AIInsight.prediction_id.desc())
        )
        if is_active is not None:
            stmt = stmt.where(AIInsight.is_active == is_active)
        return db.scalar(stmt.limit(1))

    def inventory(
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

    def list_for_business(
        self,
        db: Session,
        *,
        business_id: int,
        skip: int,
        limit: int,
        prediction_type: str | None,
        is_active: bool | None,
    ) -> list[AIInsight]:
        stmt = select(AIInsight).where(AIInsight.business_id == business_id)

        if prediction_type:
            stmt = stmt.where(
                AIInsight.prediction_type == prediction_type.upper()
            )

        if is_active is not None:
            stmt = stmt.where(AIInsight.is_active == is_active)

        return list(
            db.scalars(
                stmt.order_by(AIInsight.prediction_id.desc())
                .offset(skip)
                .limit(limit)
            ).all()
        )

    def count_for_business(
        self,
        db: Session,
        *,
        business_id: int,
        prediction_type: str | None,
        is_active: bool | None,
    ) -> int:
        stmt = (
            select(func.count())
            .select_from(AIInsight)
            .where(AIInsight.business_id == business_id)
        )

        if prediction_type:
            stmt = stmt.where(
                AIInsight.prediction_type == prediction_type.upper()
            )

        if is_active is not None:
            stmt = stmt.where(AIInsight.is_active == is_active)

        return int(db.scalar(stmt) or 0)


repository = AIInsightRepository()
