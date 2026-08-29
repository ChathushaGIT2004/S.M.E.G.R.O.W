from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.ai_insight import AIInsight
from app.models.ai_model_run import AIModelRun


class AIAutomationRepository:
    def create_run(self, db: Session, run: AIModelRun) -> AIModelRun:
        db.add(run)
        db.flush()
        return run

    def get_run(self, db: Session, run_id: int) -> AIModelRun | None:
        return db.get(AIModelRun, run_id)

    def latest_run(
        self,
        db: Session,
        *,
        business_id: int,
        prediction_type: str | None = None,
        domain: str | None = None,
        run_type: str | None = None,
        status: str | None = None,
    ) -> AIModelRun | None:
        stmt = select(AIModelRun).where(AIModelRun.business_id == business_id)
        if prediction_type:
            stmt = stmt.where(AIModelRun.prediction_type == prediction_type)
        if domain:
            stmt = stmt.where(AIModelRun.domain == domain)
        if run_type:
            stmt = stmt.where(AIModelRun.run_type == run_type)
        if status:
            stmt = stmt.where(AIModelRun.status == status)
        stmt = stmt.order_by(AIModelRun.created_at.desc(), AIModelRun.run_id.desc())
        return db.scalar(stmt)

    def list_runs(
        self,
        db: Session,
        *,
        business_id: int,
        skip: int = 0,
        limit: int = 100,
    ) -> list[AIModelRun]:
        stmt = (
            select(AIModelRun)
            .where(AIModelRun.business_id == business_id)
            .order_by(AIModelRun.created_at.desc(), AIModelRun.run_id.desc())
            .offset(skip)
            .limit(limit)
        )
        return list(db.scalars(stmt).all())

    def count_on_demand_since(
        self,
        db: Session,
        *,
        business_id: int,
        since: datetime,
    ) -> int:
        return int(
            db.scalar(
                select(func.count(func.distinct(AIModelRun.request_id)))
                .where(
                    AIModelRun.business_id == business_id,
                    AIModelRun.run_type == "ON_DEMAND",
                    AIModelRun.request_id.is_not(None),
                    AIModelRun.created_at >= since,
                    AIModelRun.status.in_(["RUNNING", "SUCCESS", "FAILED"]),
                )
            )
            or 0
        )

    def latest_insight(
        self,
        db: Session,
        *,
        business_id: int,
        prediction_type: str,
    ) -> AIInsight | None:
        stmt = (
            select(AIInsight)
            .where(
                AIInsight.business_id == business_id,
                AIInsight.prediction_type == prediction_type,
                AIInsight.is_active.is_(True),
            )
            .order_by(AIInsight.generated_at.desc(), AIInsight.prediction_id.desc())
        )
        return db.scalar(stmt)


repository = AIAutomationRepository()
