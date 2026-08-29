from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from app.core.api_response import APIResponse
from app.core.session import get_db
from app.core.business_context import business_context, request_meta
from app.domains.sales.documents.schema import (
    ConvertQuotationRequest,
    SalesCancelRequest,
    SalesDocumentCreate,
    SalesDocumentListRead,
    SalesDocumentRead,
    SalesDocumentUpdate,
    SalesLineCreate,
    SalesLineUpdate,
    SalesPaymentRequest,
)
from app.domains.sales.documents.service import service
from app.domains.sales.documents.document_service import document_delivery_service

router = APIRouter(prefix="/sales-documents", tags=["Sales Documents"])


def ctx(request: Request):
    business_id, business_user_id, _ = business_context(request)
    ip, device = request_meta(request)
    return business_id, business_user_id, ip, device


@router.post("", response_model=APIResponse[SalesDocumentRead])
def create_sales_document(payload: SalesDocumentCreate, request: Request, db: Session = Depends(get_db)):
    b, u, ip, d = ctx(request)
    return service.create(db, payload=payload, business_id=b, business_user_id=u, ip_address=ip, device_info=d)


@router.get("", response_model=APIResponse[SalesDocumentListRead])
def list_sales_documents(
    request: Request,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    document_type: str | None = None,
    document_status: str | None = None,
    customer_id: int | None = None,
    db: Session = Depends(get_db),
):
    b, _, _ = business_context(request)
    return service.get_all(db, business_id=b, skip=skip, limit=limit, document_type=document_type, document_status=document_status, customer_id=customer_id)


@router.get("/{document_id}", response_model=APIResponse[SalesDocumentRead])
def get_sales_document(document_id: int, request: Request, db: Session = Depends(get_db)):
    b, _, _ = business_context(request)
    return service.get(db, document_id=document_id, business_id=b)


@router.patch("/{document_id}", response_model=APIResponse[SalesDocumentRead])
def update_sales_document(document_id: int, payload: SalesDocumentUpdate, request: Request, db: Session = Depends(get_db)):
    b, u, ip, d = ctx(request)
    return service.update(db, document_id=document_id, payload=payload, business_id=b, business_user_id=u, ip_address=ip, device_info=d)


@router.post("/{document_id}/lines", response_model=APIResponse[SalesDocumentRead])
def add_sales_line(document_id: int, payload: SalesLineCreate, request: Request, db: Session = Depends(get_db)):
    b, u, ip, d = ctx(request)
    return service.add_line(db, document_id=document_id, payload=payload, business_id=b, business_user_id=u, ip_address=ip, device_info=d)


@router.patch("/{document_id}/lines/{line_id}", response_model=APIResponse[SalesDocumentRead])
def update_sales_line(document_id: int, line_id: int, payload: SalesLineUpdate, request: Request, db: Session = Depends(get_db)):
    b, u, ip, d = ctx(request)
    return service.update_line(db, document_id=document_id, line_id=line_id, payload=payload, business_id=b, business_user_id=u, ip_address=ip, device_info=d)


@router.delete("/{document_id}/lines/{line_id}", response_model=APIResponse[SalesDocumentRead])
def delete_sales_line(document_id: int, line_id: int, request: Request, db: Session = Depends(get_db)):
    b, u, ip, d = ctx(request)
    return service.delete_line(db, document_id=document_id, line_id=line_id, business_id=b, business_user_id=u, ip_address=ip, device_info=d)


@router.post("/{quotation_id}/convert-to-invoice", response_model=APIResponse[SalesDocumentRead])
def convert_quotation(quotation_id: int, payload: ConvertQuotationRequest, request: Request, db: Session = Depends(get_db)):
    b, u, ip, d = ctx(request)
    return service.convert_quotation_to_invoice(db, quotation_id=quotation_id, payload=payload, business_id=b, business_user_id=u, ip_address=ip, device_info=d)


@router.post("/{document_id}/issue", response_model=APIResponse[SalesDocumentRead])
def issue_sales_document(document_id: int, request: Request, db: Session = Depends(get_db)):
    b, u, ip, d = ctx(request)
    return service.issue(db, document_id=document_id, business_id=b, business_user_id=u, ip_address=ip, device_info=d)


@router.post("/{document_id}/payments", response_model=APIResponse[SalesDocumentRead])
def record_sales_payment(document_id: int, payload: SalesPaymentRequest, request: Request, db: Session = Depends(get_db)):
    b, u, ip, d = ctx(request)
    return service.record_payment(db, document_id=document_id, payload=payload, business_id=b, business_user_id=u, ip_address=ip, device_info=d)


@router.post("/{document_id}/cancel", response_model=APIResponse[SalesDocumentRead])
def cancel_sales_document(document_id: int, payload: SalesCancelRequest, request: Request, db: Session = Depends(get_db)):
    b, u, ip, d = ctx(request)
    return service.cancel(db, document_id=document_id, payload=payload, business_id=b, business_user_id=u, ip_address=ip, device_info=d)


@router.delete("/{document_id}", response_model=APIResponse[None])
def delete_sales_document(document_id: int, request: Request, db: Session = Depends(get_db)):
    b, u, ip, d = ctx(request)
    return service.delete(db, document_id=document_id, business_id=b, business_user_id=u, ip_address=ip, device_info=d)


@router.get("/{document_id}/pdf")
def download_sales_document_pdf(document_id: int, request: Request, db: Session = Depends(get_db)):
    b, _, _ = business_context(request)
    document, stream = document_delivery_service.pdf(db, business_id=b, document_id=document_id)
    filename = f"{document.document_type.lower()}-{document.document_number or document.document_id}.pdf"
    return StreamingResponse(stream, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@router.get("/{document_id}/digital-link", response_model=APIResponse[dict])
def get_digital_invoice_link(document_id: int, request: Request, db: Session = Depends(get_db)):
    b, _, _ = business_context(request)
    data = document_delivery_service.digital_link(db, business_id=b, document_id=document_id)
    return APIResponse(success=True, message="Digital invoice link created successfully.", data=data, error=None)


@router.post("/{document_id}/email", response_model=APIResponse[dict])
def email_sales_document(document_id: int, request: Request, to_email: str | None = None, db: Session = Depends(get_db)):
    b, _, _ = business_context(request)
    data = document_delivery_service.email(db, business_id=b, document_id=document_id, to_email=to_email)
    return APIResponse(success=True, message="Sales document emailed successfully.", data=data, error=None)
