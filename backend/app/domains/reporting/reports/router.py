from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.session import get_db
from app.core.business_context import business_context
from app.domains.reporting.reports.schema import ReportPreviewRequest, TemplateCreate, TemplateUpdate
from app.domains.reporting.reports.service import service as legacy_service
from app.domains.reporting.reports.service_v2 import service_v2

router = APIRouter(prefix="/reports", tags=["Reports & Export"])


@router.get("/catalog")
def catalog(request: Request, db: Session = Depends(get_db)):
    _, business_user_id, _ = business_context(request)
    return service_v2.catalog(db, business_user_id)


@router.post("/generate")
def generate_report(data: ReportPreviewRequest, request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, _ = business_context(request)
    return service_v2.generate(db, business_id=business_id, business_user_id=business_user_id, config=data.configuration, template_id=data.template_id, record_run=True, export_format="PREVIEW")


@router.post("/preview")
def preview_report(data: ReportPreviewRequest, request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, _ = business_context(request)
    return service_v2.generate(db, business_id=business_id, business_user_id=business_user_id, config=data.configuration, template_id=data.template_id, record_run=False)


@router.post("/export/{fmt}")
def export_report(fmt: str, data: ReportPreviewRequest, request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, _ = business_context(request)
    filename, media_type, stream = service_v2.export(db, business_id=business_id, business_user_id=business_user_id, config=data.configuration, fmt=fmt, template_id=data.template_id)
    return StreamingResponse(stream, media_type=media_type, headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@router.get("/templates")
def list_templates(request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, _ = business_context(request)
    return service_v2.list_templates(db, business_id, business_user_id)


@router.post("/templates")
def create_template(data: TemplateCreate, request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, _ = business_context(request)
    return service_v2.create_template(db, business_id, business_user_id, data)


@router.patch("/templates/{template_id}")
def update_template(template_id: int, data: TemplateUpdate, request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, _ = business_context(request)
    return service_v2.update_template(db, business_id, business_user_id, template_id, data)


@router.delete("/templates/{template_id}")
def delete_template(template_id: int, request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, _ = business_context(request)
    return service_v2.delete_template(db, business_id, business_user_id, template_id)


@router.post("/templates/{template_id}/run")
def run_template(template_id: int, request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, _ = business_context(request)
    return service_v2.run_template(db, business_id, business_user_id, template_id)


@router.get("/runs")
def report_history(request: Request, limit: int = 100, db: Session = Depends(get_db)):
    business_id, _, _ = business_context(request)
    return service_v2.list_runs(db, business_id, limit)


# ------------------------------------------------------------------
# Legacy export routes kept for compatibility with earlier SMEGROW UI.
# ------------------------------------------------------------------
@router.get("/{report_type}/xlsx")
def export_xlsx(report_type: str, request: Request, start_date: date | None = None, end_date: date | None = None, as_of_date: date | None = None, db: Session = Depends(get_db)):
    b, _, _ = business_context(request)
    title, stream = legacy_service.xlsx(db, business_id=b, report_type=report_type, start_date=start_date, end_date=end_date, as_of_date=as_of_date)
    filename = report_type.replace("/", "-") + ".xlsx"
    return StreamingResponse(stream, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@router.get("/{report_type}/pdf")
def export_pdf(report_type: str, request: Request, start_date: date | None = None, end_date: date | None = None, as_of_date: date | None = None, db: Session = Depends(get_db)):
    b, _, _ = business_context(request)
    title, stream = legacy_service.pdf(db, business_id=b, report_type=report_type, start_date=start_date, end_date=end_date, as_of_date=as_of_date)
    filename = report_type.replace("/", "-") + ".pdf"
    return StreamingResponse(stream, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{filename}"'})
