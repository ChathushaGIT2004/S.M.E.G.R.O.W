from __future__ import annotations

import os
import time
from uuid import uuid4
from datetime import datetime, time as dt_time, timezone
from typing import Callable
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.integrations.ml_client import MLClient
from app.models.ai_insight import AIInsight
from app.models.ai_model_run import AIModelRun
from app.models.business import Business
from app.domains.intelligence.insights.service import AIInsightService

from .policy import DOMAIN_MODELS, policy
from .repository import repository
from .schema import (
    AIAccessRead,
    AILatestDomainRead,
    AIModelRunRead,
    AIRefreshRead,
    AISavedInsightRead,
    AISchedulerStatusRead,
)


APP_TZ = ZoneInfo(os.getenv("AI_SCHEDULER_TIMEZONE", "Asia/Colombo"))


class AIAutomationService:
    def __init__(self) -> None:
        self.ml_timeout = float(os.getenv("AI_AUTOMATION_ML_TIMEOUT_SECONDS", "25"))

    def _insight_service(self) -> AIInsightService:
        svc = AIInsightService()
        svc.ml = MLClient(timeout=self.ml_timeout)
        return svc

    @staticmethod
    def _as_access(db: Session, business_id: int) -> AIAccessRead:
        access = policy.resolve(db, business_id)
        enabled = sorted({
            model
            for models in DOMAIN_MODELS.values()
            for model in models
            if access.allows_prediction(model)
        })
        return AIAccessRead(
            plan_name=access.plan_name,
            scheduled_ai=access.scheduled_ai,
            schedule_cadence=access.schedule_cadence,
            on_demand_ai=access.on_demand_ai,
            on_demand_limit_per_day=access.on_demand_limit_per_day,
            on_demand_cooldown_seconds=access.on_demand_cooldown_seconds,
            enabled_models=enabled,
        )

    @staticmethod
    def _insight_read(insight: AIInsight) -> AISavedInsightRead:
        return AISavedInsightRead(
            prediction_id=insight.prediction_id,
            prediction_type=insight.prediction_type,
            title=insight.title,
            status=insight.status,
            confidence_score=(
                float(insight.confidence_score)
                if insight.confidence_score is not None
                else None
            ),
            risk_level=insight.risk_level,
            generated_at=insight.generated_at,
            model_name=insight.model_name,
            model_version=insight.model_version,
            prediction_result=insight.prediction_result or {},
        )

    def latest_domain(
        self,
        db: Session,
        *,
        business_id: int,
        domain: str,
    ) -> AILatestDomainRead:
        key = domain.strip().lower()
        if key not in DOMAIN_MODELS:
            raise HTTPException(status_code=404, detail=f"Unknown AI domain: {domain}")

        access = policy.resolve(db, business_id)
        models = access.models_for_domain(key)
        insights = []
        for prediction_type in models:
            row = repository.latest_insight(
                db,
                business_id=business_id,
                prediction_type=prediction_type,
            )
            if row is not None:
                insights.append(row)

        latest_generated_at = max(
            (x.generated_at for x in insights if x.generated_at is not None),
            default=None,
        )

        return AILatestDomainRead(
            domain=key,
            access=self._as_access(db, business_id),
            latest_generated_at=latest_generated_at,
            insights=[self._insight_read(x) for x in insights],
        )

    def _generator(
        self,
        svc: AIInsightService,
        *,
        prediction_type: str,
        db: Session,
        business_id: int,
        business_user_id: int | None,
    ) -> Callable[[], object]:
        common = dict(
            db=db,
            business_id=business_id,
            business_user_id=business_user_id,
            ip_address=None,
            device_info={"source": "AI_AUTOMATION"},
        )
        mapping: dict[str, Callable[[], object]] = {
            "SALES_FORECAST": lambda: svc.generate_sales_forecast(
                **common, horizon_days=30
            ),
            "DEMAND_FORECAST": lambda: svc.generate_demand_forecast(
                **common, horizon_days=30, max_items=50
            ),
            "STOCK_RECOMMENDATION": lambda: svc.generate_stock_recommendation(
                **common, horizon_days=30, lead_time_days=7, safety_days=3, max_items=50
            ),
            "BUSINESS_SCORE": lambda: svc.generate_business_performance(
                **common, lookback_days=90
            ),
            "FEEDBACK_SENTIMENT": lambda: svc.generate_feedback_sentiment(
                **common, days=365
            ),
            "EXTERNAL_RISK": lambda: svc.generate_external_risk(
                **common, horizon_days=30
            ),
            "FINANCIAL_ANOMALY": lambda: svc.generate_financial_anomaly(
                **common, lookback_days=365, max_results=20
            ),
            "SUPPLIER_LEAD_TIME": lambda: svc.generate_supplier_lead_time(
                **common, history_days=1095, max_suppliers=50
            ),
            "INVENTORY_MOVEMENT": lambda: svc.generate_inventory_movement(
                **common, lookback_days=365, max_items=100
            ),
            "DYNAMIC_REORDER": lambda: svc.generate_dynamic_reorder(
                **common, horizon_days=30, service_level=0.95, max_items=50
            ),
            "EVENT_AWARE_PLANNING": lambda: svc.generate_event_aware_planning(
                **common, horizon_days=60, max_events=5, max_items=50
            ),
        }
        try:
            return mapping[prediction_type]
        except KeyError as exc:
            raise ValueError(f"Unsupported scheduled prediction type: {prediction_type}") from exc

    def run_model(
        self,
        db: Session,
        *,
        business_id: int,
        prediction_type: str,
        run_type: str,
        domain: str | None,
        business_user_id: int | None,
        request_id: str | None = None,
    ) -> AIModelRun:
        started = datetime.now(timezone.utc)
        run = AIModelRun(
            business_id=business_id,
            prediction_type=prediction_type,
            domain=domain,
            run_type=run_type,
            request_id=request_id,
            triggered_by=business_user_id,
            status="RUNNING",
            started_at=started,
            run_metadata={"ml_timeout_seconds": self.ml_timeout},
        )
        repository.create_run(db, run)
        db.commit()
        run_id = run.run_id

        try:
            svc = self._insight_service()
            response = self._generator(
                svc,
                prediction_type=prediction_type,
                db=db,
                business_id=business_id,
                business_user_id=business_user_id,
            )()

            data = getattr(response, "data", None)
            insight_id = getattr(data, "prediction_id", None)
            if insight_id is None and isinstance(data, dict):
                insight_id = data.get("prediction_id")

            insight = db.get(AIInsight, insight_id) if insight_id else None
            run = db.get(AIModelRun, run_id)
            completed = datetime.now(timezone.utc)
            run.status = "SUCCESS" if bool(getattr(response, "success", True)) else "FAILED"
            run.completed_at = completed
            run.duration_ms = int((completed - started).total_seconds() * 1000)
            run.insight_id = insight_id
            run.error_message = None if run.status == "SUCCESS" else str(getattr(response, "error", None) or "Model returned an unavailable result.")
            if insight is not None:
                run.model_name = insight.model_name
                run.model_version = insight.model_version
            db.commit()
            db.refresh(run)
            return run

        except Exception as exc:
            db.rollback()
            run = db.get(AIModelRun, run_id)
            if run is None:
                run = AIModelRun(
                    run_id=run_id,
                    business_id=business_id,
                    prediction_type=prediction_type,
                    domain=domain,
                    run_type=run_type,
                    request_id=request_id,
                    triggered_by=business_user_id,
                    status="FAILED",
                    started_at=started,
                )
                db.add(run)
            completed = datetime.now(timezone.utc)
            run.status = "FAILED"
            run.completed_at = completed
            run.duration_ms = int((completed - started).total_seconds() * 1000)
            run.error_message = str(exc)[:4000]
            db.commit()
            db.refresh(run)
            return run

    def _today_start_utc(self) -> datetime:
        local_now = datetime.now(APP_TZ)
        local_midnight = datetime.combine(local_now.date(), dt_time.min, tzinfo=APP_TZ)
        return local_midnight.astimezone(timezone.utc)

    def refresh_domain(
        self,
        db: Session,
        *,
        business_id: int,
        business_user_id: int,
        domain: str,
    ) -> AIRefreshRead:
        key = domain.strip().lower()
        if key not in DOMAIN_MODELS:
            raise HTTPException(status_code=404, detail=f"Unknown AI domain: {domain}")

        access = policy.resolve(db, business_id)
        if not access.on_demand_ai:
            raise HTTPException(
                status_code=403,
                detail="Instant AI refresh is available only on a Premium/Pro plan or a plan with on_demand_ai enabled.",
            )

        models = access.models_for_domain(key)
        if not models:
            raise HTTPException(status_code=403, detail="No AI models are enabled for this domain on the current plan.")

        used_today = repository.count_on_demand_since(
            db,
            business_id=business_id,
            since=self._today_start_utc(),
        )
        if used_today >= access.on_demand_limit_per_day:
            raise HTTPException(
                status_code=429,
                detail=f"Daily Premium AI refresh limit reached ({access.on_demand_limit_per_day}).",
            )

        latest = repository.latest_run(
            db,
            business_id=business_id,
            domain=key,
            run_type="ON_DEMAND",
            status="SUCCESS",
        )
        if (
            latest is not None
            and latest.completed_at is not None
            and access.on_demand_cooldown_seconds > 0
        ):
            age = datetime.now(timezone.utc) - latest.completed_at.astimezone(timezone.utc)
            if age.total_seconds() < access.on_demand_cooldown_seconds:
                return AIRefreshRead(
                    domain=key,
                    reused_recent_result=True,
                    message="A recent Premium refresh already exists, so SMEGROW reused it instead of rerunning the same models.",
                    runs=[AIModelRunRead.model_validate(latest)],
                    latest=self.latest_domain(db, business_id=business_id, domain=key),
                )

        request_id = str(uuid4())
        runs = [
            self.run_model(
                db,
                business_id=business_id,
                prediction_type=prediction_type,
                run_type="ON_DEMAND",
                domain=key,
                business_user_id=business_user_id,
                request_id=request_id,
            )
            for prediction_type in models
        ]

        return AIRefreshRead(
            domain=key,
            reused_recent_result=False,
            message="Premium AI refresh completed. Successful model outputs were saved to ai_insights.",
            runs=[AIModelRunRead.model_validate(x) for x in runs],
            latest=self.latest_domain(db, business_id=business_id, domain=key),
        )

    def run_scheduled_frequency(self, db: Session, *, frequency: str) -> dict:
        frequency = frequency.upper()
        businesses = list(
            db.scalars(
                select(Business).where(Business.status.in_(["ACTIVE", "active"]))
            ).all()
        )
        summary = {
            "frequency": frequency,
            "businesses_seen": len(businesses),
            "businesses_run": 0,
            "runs": 0,
            "success": 0,
            "failed": 0,
            "skipped": 0,
        }

        for business in businesses:
            access = policy.resolve(db, business.business_id)
            models = access.models_for_frequency(frequency)
            if not models:
                summary["skipped"] += 1
                continue

            summary["businesses_run"] += 1
            for prediction_type in models:
                run = self.run_model(
                    db,
                    business_id=business.business_id,
                    prediction_type=prediction_type,
                    run_type=f"SCHEDULED_{frequency}",
                    domain=None,
                    business_user_id=None,
                )
                summary["runs"] += 1
                if run.status == "SUCCESS":
                    summary["success"] += 1
                else:
                    summary["failed"] += 1

        return summary

    def scheduler_status(self, db: Session, *, business_id: int) -> AISchedulerStatusRead:
        from .scheduler import scheduler_runtime_status

        latest = repository.latest_run(db, business_id=business_id)
        runtime = scheduler_runtime_status()
        return AISchedulerStatusRead(
            scheduler_enabled=runtime["enabled"],
            timezone=runtime["timezone"],
            daily_schedule=runtime["daily_schedule"],
            weekly_schedule=runtime["weekly_schedule"],
            access=self._as_access(db, business_id),
            latest_run=AIModelRunRead.model_validate(latest) if latest else None,
        )

    def list_runs(self, db: Session, *, business_id: int, skip: int, limit: int) -> list[AIModelRunRead]:
        return [
            AIModelRunRead.model_validate(x)
            for x in repository.list_runs(db, business_id=business_id, skip=skip, limit=limit)
        ]


service = AIAutomationService()
