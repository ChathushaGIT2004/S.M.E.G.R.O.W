from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.activity_log import ActivityLog
from app.models.reporting import ReportRun, ReportTemplate


class ReportingRepository:
    def list_templates(self, db: Session, business_id: int, business_user_id: int):
        stmt = select(ReportTemplate).where(
            ReportTemplate.business_id == business_id,
            ReportTemplate.status == "ACTIVE",
        ).order_by(ReportTemplate.updated_at.desc())
        return [x for x in db.scalars(stmt).all() if x.is_shared or x.created_by == business_user_id]

    def get_template(self, db: Session, business_id: int, template_id: int):
        return db.scalar(select(ReportTemplate).where(ReportTemplate.business_id == business_id, ReportTemplate.template_id == template_id))

    def create_template(self, db: Session, item: ReportTemplate):
        db.add(item); db.commit(); db.refresh(item); return item

    def save_template(self, db: Session, item: ReportTemplate):
        db.commit(); db.refresh(item); return item

    @staticmethod
    def _run_from_log(log: ActivityLog) -> ReportRun:
        data = dict(log.new_value or {})
        return ReportRun(
            run_id=log.log_id,
            business_id=log.business_id,
            template_id=data.get("template_id") or log.entity_id,
            generated_by=log.business_user_id,
            report_name=data.get("report_name") or log.action_description or "Report",
            report_key=data.get("report_key") or "custom",
            configuration_snapshot=data.get("configuration_snapshot") or {},
            export_format=data.get("export_format") or "PREVIEW",
            status=data.get("status") or log.action_status or "SUCCESS",
            row_count=int(data.get("row_count") or 0),
            error_message=data.get("error_message") or log.failure_reason,
            generated_at=log.created_at,
        )

    def list_runs(self, db: Session, business_id: int, limit: int = 100):
        rows = list(db.scalars(
            select(ActivityLog).where(
                ActivityLog.business_id == business_id,
                ActivityLog.action_type == "REPORT_GENERATED",
                ActivityLog.module_type == "REPORTING",
            ).order_by(ActivityLog.created_at.desc(), ActivityLog.log_id.desc()).limit(limit)
        ).all())
        return [self._run_from_log(x) for x in rows]

    def create_run(self, db: Session, item: ReportRun):
        log = ActivityLog(
            business_id=item.business_id,
            business_user_id=item.generated_by,
            action_type="REPORT_GENERATED",
            module_type="REPORTING",
            action_description=f"Generated report: {item.report_name}",
            entity_id=item.template_id,
            entity_type="REPORT_TEMPLATE" if item.template_id else "REPORT",
            new_value={
                "template_id": item.template_id,
                "report_name": item.report_name,
                "report_key": item.report_key,
                "configuration_snapshot": item.configuration_snapshot or {},
                "export_format": item.export_format,
                "status": item.status,
                "row_count": int(item.row_count or 0),
                "error_message": item.error_message,
            },
            action_status=item.status,
            failure_reason=item.error_message,
        )
        db.add(log); db.commit(); db.refresh(log)
        return self._run_from_log(log)


repository = ReportingRepository()
