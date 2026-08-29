from __future__ import annotations

from datetime import datetime

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.ai_insight import AIInsight
from app.models.business_user import BusinessUser
from app.models.reporting import ReportRun, ReportTemplate
from app.models.user import User
from app.domains.hr.permissions import resolve_member_permissions
from app.domains.reporting.reports.catalog import DOMAIN_PERMISSIONS, STANDARD_REPORTS, catalog_payload
from app.domains.reporting.reports.engine import engine
from app.domains.reporting.reports.exporter import exporter
from app.domains.reporting.reports.repository import repository
from app.domains.reporting.reports.schema import ReportConfiguration, TemplateCreate, TemplateUpdate

STANDARD_DOMAIN = {x[0]: x[2] for x in STANDARD_REPORTS}


class ReportingService:
    def _membership(self, db: Session, business_user_id: int):
        item = db.get(BusinessUser, business_user_id)
        if not item: raise HTTPException(403, "Active business membership required.")
        return item

    def _allowed(self, db: Session, business_user_id: int, permission: str):
        member = self._membership(db, business_user_id)
        role = str(member.role or "").upper()
        if role == "OWNER": return True
        allowed = resolve_member_permissions(role, member.permission_profile, member.permission_overrides)
        return "*" in allowed or permission in allowed

    def require_config_access(self, db: Session, business_user_id: int, config: ReportConfiguration):
        domain = STANDARD_DOMAIN.get(str(config.report_key or "").lower(), config.domain)
        permission = DOMAIN_PERMISSIONS.get(domain)
        if permission and not self._allowed(db, business_user_id, permission):
            raise HTTPException(403, f"This report requires access to {domain.replace('_',' ').title()} data.")
        if config.include_ai_insight and not self._allowed(db, business_user_id, "AI_INSIGHTS_READ"):
            raise HTTPException(403, "AI insight access is required to include business insights.")

    def catalog(self, db: Session, business_user_id: int):
        payload = catalog_payload()
        allowed_domains = {}
        for key, item in payload["domains"].items():
            permission = DOMAIN_PERMISSIONS.get(key)
            if not permission or self._allowed(db, business_user_id, permission): allowed_domains[key] = item
        payload["domains"] = allowed_domains
        payload["standard_reports"] = [x for x in payload["standard_reports"] if x["domain"] in allowed_domains or (x["domain"]=="accounting" and self._allowed(db,business_user_id,"ACCOUNTING_READ"))]
        payload["capabilities"] = {
            "can_generate": self._allowed(db,business_user_id,"REPORTS_READ"),
            "can_save_templates": self._allowed(db,business_user_id,"REPORTS_CREATE"),
            "can_include_ai": self._allowed(db,business_user_id,"AI_INSIGHTS_READ"),
        }
        return payload

    def _attach_ai(self, db: Session, business_id: int, report: dict, config: ReportConfiguration):
        if not config.include_ai_insight: return report
        domain = report.get("domain") or config.domain
        stmt = select(AIInsight).where(AIInsight.business_id==business_id, AIInsight.is_active.is_(True), AIInsight.status.ilike("completed"))
        if domain: stmt = stmt.where((AIInsight.module_type.ilike(f"%{domain}%")) | (AIInsight.prediction_type.ilike(f"%{domain}%")))
        item = db.scalar(stmt.order_by(AIInsight.generated_at.desc()).limit(1))
        if item:
            insight = item.description or item.title
            if insight: report.setdefault("notes", []).append(f"Business Insight: {insight}")
            recs = item.recommendations
            if isinstance(recs, list):
                report["notes"].extend([f"Suggestion: {str(x)}" for x in recs[:3]])
            elif isinstance(recs, dict):
                for value in list(recs.values())[:3]: report["notes"].append(f"Suggestion: {str(value)}")
        else:
            report.setdefault("notes", []).append("No recent saved AI insight was available for this report domain.")
        return report

    def generate(self, db: Session, *, business_id: int, business_user_id: int, config: ReportConfiguration, template_id: int | None = None, record_run: bool = True, export_format: str = "PREVIEW"):
        self.require_config_access(db, business_user_id, config)
        report = engine.build(db,business_id=business_id,business_user_id=business_user_id,config=config)
        report = self._attach_ai(db,business_id,report,config)
        if record_run:
            run = ReportRun(business_id=business_id,template_id=template_id,generated_by=business_user_id,report_name=report["title"],report_key=report["report_key"],configuration_snapshot=config.model_dump(mode="json"),export_format=export_format.upper(),status="SUCCESS",row_count=report["row_count"])
            run=repository.create_run(db,run);report["run_id"]=run.run_id
        return report

    def export(self, db: Session, *, business_id: int, business_user_id: int, config: ReportConfiguration, fmt: str, template_id: int | None = None):
        fmt=fmt.upper()
        report=self.generate(db,business_id=business_id,business_user_id=business_user_id,config=config,template_id=template_id,record_run=True,export_format=fmt)
        if fmt=="PDF": stream=exporter.pdf(report); media="application/pdf"; ext="pdf"
        elif fmt=="XLSX": stream=exporter.xlsx(report); media="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"; ext="xlsx"
        elif fmt=="CSV": stream=exporter.csv(report); media="text/csv; charset=utf-8"; ext="csv"
        else: raise HTTPException(400,"Supported export formats are PDF, XLSX and CSV.")
        filename="-".join(report["title"].lower().replace("/"," ").split())[:100]+f".{ext}"
        return filename,media,stream

    def list_templates(self,db,business_id,business_user_id):
        items=repository.list_templates(db,business_id,business_user_id)
        result=[]
        for item in items:
            creator=None
            if item.created_by:
                bu=db.get(BusinessUser,item.created_by); user=db.get(User,bu.user_id) if bu else None; creator=user.name if user else None
            result.append({c.name:getattr(item,c.name) for c in item.__table__.columns} | {"created_by_name":creator})
        return result

    def create_template(self,db,business_id,business_user_id,data:TemplateCreate):
        cfg=ReportConfiguration(**data.configuration); self.require_config_access(db,business_user_id,cfg)
        item=ReportTemplate(business_id=business_id,created_by=business_user_id,name=data.name.strip(),description=data.description,domain=data.domain.lower(),configuration=cfg.model_dump(mode="json"),is_shared=data.is_shared,status="ACTIVE")
        return repository.create_template(db,item)

    def update_template(self,db,business_id,business_user_id,template_id:int,data:TemplateUpdate):
        item=repository.get_template(db,business_id,template_id)
        if not item: raise HTTPException(404,"Report template not found.")
        if item.created_by!=business_user_id and not self._allowed(db,business_user_id,"REPORTS_UPDATE"): raise HTTPException(403,"Only the creator or an authorized user can edit this report template.")
        if data.name is not None:item.name=data.name.strip()
        if data.description is not None:item.description=data.description
        if data.configuration is not None:
            cfg=ReportConfiguration(**data.configuration);self.require_config_access(db,business_user_id,cfg);item.configuration=cfg.model_dump(mode="json");item.domain=cfg.domain
        if data.is_shared is not None:item.is_shared=data.is_shared
        if data.status is not None:item.status=data.status.upper()
        return repository.save_template(db,item)

    def delete_template(self,db,business_id,business_user_id,template_id:int):
        item=repository.get_template(db,business_id,template_id)
        if not item: raise HTTPException(404,"Report template not found.")
        if item.created_by!=business_user_id and not self._allowed(db,business_user_id,"REPORTS_DELETE"): raise HTTPException(403,"Only the creator or an authorized user can delete this report template.")
        item.status="DELETED";repository.save_template(db,item);return {"template_id":template_id,"status":"DELETED"}

    def run_template(self,db,business_id,business_user_id,template_id:int):
        item=repository.get_template(db,business_id,template_id)
        if not item or item.status!="ACTIVE": raise HTTPException(404,"Report template not found.")
        if not item.is_shared and item.created_by!=business_user_id: raise HTTPException(403,"This report template is private.")
        cfg=ReportConfiguration(**item.configuration); return self.generate(db,business_id=business_id,business_user_id=business_user_id,config=cfg,template_id=template_id,record_run=True)

    def list_runs(self,db,business_id,limit=100):
        items=repository.list_runs(db,business_id,min(max(limit,1),200)); result=[]
        for item in items:
            generator=None
            if item.generated_by:
                bu=db.get(BusinessUser,item.generated_by); user=db.get(User,bu.user_id) if bu else None; generator=user.name if user else None
            result.append(item.to_dict() | {"generated_by_name":generator})
        return result


service_v2=ReportingService()
