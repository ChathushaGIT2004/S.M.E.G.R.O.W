from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from sqlalchemy.orm import Session
from fastapi.responses import Response

from app.core.api_response import APIResponse
from app.core.session import get_db
from app.domains.business.admin.schema import (
    ActivityListRead,
    AdminConfigRead,
    AdminSummaryRead,
    BusinessDeleteRead,
    BusinessDeleteRequest,
    InvitationCreate,
    InvitationListRead,
    InvitationRead,
    MemberListRead,
    MemberPermissionUpdate,
    MemberProfileUpdate,
    MemberRead,
    MemberStatusRequest,
    TransferOwnershipRequest,
)
from app.domains.business.admin.service import service
from app.domains.business.admin.data_import import service as data_import_service
from app.domains.business.admin.data_import import export_service as data_export_service
from app.core.business_context import business_context, request_meta
from app.core.activity import write_activity

router = APIRouter(prefix="/business-admin", tags=["Business Administration"])


def ctx(request: Request):
    business_id, business_user_id, role = business_context(request)
    ip_address, device_info = request_meta(request)
    return business_id, business_user_id, role, ip_address, device_info


@router.get("/config", response_model=APIResponse[AdminConfigRead])
def config(request: Request, db: Session = Depends(get_db)):
    b, u, _, _, _ = ctx(request)
    return service.config(db, business_id=b, actor_id=u)


@router.get("/summary", response_model=APIResponse[AdminSummaryRead])
def summary(request: Request, db: Session = Depends(get_db)):
    b, u, _, _, _ = ctx(request)
    return service.summary(db, business_id=b, actor_id=u)


@router.get("/members", response_model=APIResponse[MemberListRead])
def members(
    request: Request,
    search: str | None = None,
    role: str | None = None,
    status: str | None = None,
    db: Session = Depends(get_db),
):
    b, u, _, _, _ = ctx(request)
    return service.list_members(db, business_id=b, actor_id=u, search=search, role=role, status=status)


@router.get("/members/{business_user_id}", response_model=APIResponse[MemberRead])
def member(business_user_id: int, request: Request, db: Session = Depends(get_db)):
    b, u, _, _, _ = ctx(request)
    return service.get_member(db, business_id=b, actor_id=u, business_user_id=business_user_id)


@router.patch("/members/{business_user_id}", response_model=APIResponse[MemberRead])
def update_member(business_user_id: int, payload: MemberProfileUpdate, request: Request, db: Session = Depends(get_db)):
    b, u, _, ip, device = ctx(request)
    return service.update_member(db,business_id=b,actor_id=u,business_user_id=business_user_id,payload=payload,ip_address=ip,device_info=device)


@router.patch("/members/{business_user_id}/permissions", response_model=APIResponse[MemberRead])
def update_permissions(business_user_id: int, payload: MemberPermissionUpdate, request: Request, db: Session = Depends(get_db)):
    b, u, _, ip, device = ctx(request)
    return service.update_permissions(db,business_id=b,actor_id=u,business_user_id=business_user_id,payload=payload,ip_address=ip,device_info=device)


@router.post("/members/{business_user_id}/suspend", response_model=APIResponse[MemberRead])
def suspend(business_user_id: int, payload: MemberStatusRequest, request: Request, db: Session = Depends(get_db)):
    b, u, _, ip, device = ctx(request)
    return service.suspend(db,business_id=b,actor_id=u,business_user_id=business_user_id,payload=payload,ip_address=ip,device_info=device)


@router.post("/members/{business_user_id}/reactivate", response_model=APIResponse[MemberRead])
def reactivate(business_user_id: int, payload: MemberStatusRequest, request: Request, db: Session = Depends(get_db)):
    b, u, _, ip, device = ctx(request)
    return service.reactivate(db,business_id=b,actor_id=u,business_user_id=business_user_id,payload=payload,ip_address=ip,device_info=device)


@router.post("/members/{business_user_id}/remove", response_model=APIResponse[MemberRead])
def remove(business_user_id: int, payload: MemberStatusRequest, request: Request, db: Session = Depends(get_db)):
    b, u, _, ip, device = ctx(request)
    return service.remove(db,business_id=b,actor_id=u,business_user_id=business_user_id,payload=payload,ip_address=ip,device_info=device)


@router.post("/business/delete", response_model=APIResponse[BusinessDeleteRead])
def delete_business(payload: BusinessDeleteRequest, request: Request, db: Session = Depends(get_db)):
    b, u, _, ip, device = ctx(request)
    return service.delete_business(db, business_id=b, actor_id=u, payload=payload, ip_address=ip, device_info=device)


@router.post("/ownership/transfer", response_model=APIResponse[MemberRead])
def transfer_ownership(payload: TransferOwnershipRequest, request: Request, db: Session = Depends(get_db)):
    b, u, _, ip, device = ctx(request)
    return service.transfer_ownership(db,business_id=b,actor_id=u,payload=payload,ip_address=ip,device_info=device)


@router.post("/invitations", response_model=APIResponse[InvitationRead])
def invite(payload: InvitationCreate, request: Request, db: Session = Depends(get_db)):
    b, u, _, ip, device = ctx(request)
    return service.create_invitation(db,business_id=b,actor_id=u,payload=payload,ip_address=ip,device_info=device)


@router.get("/invitations", response_model=APIResponse[InvitationListRead])
def invitations(request: Request, db: Session = Depends(get_db)):
    b, u, _, _, _ = ctx(request)
    return service.list_invitations(db,business_id=b,actor_id=u)


@router.post("/invitations/{invitation_id}/resend", response_model=APIResponse[InvitationRead])
def resend(invitation_id: int, request: Request, db: Session = Depends(get_db)):
    b, u, _, ip, device = ctx(request)
    return service.resend_invitation(db,business_id=b,actor_id=u,invitation_id=invitation_id,ip_address=ip,device_info=device)


@router.post("/invitations/{invitation_id}/cancel", response_model=APIResponse[InvitationRead])
def cancel(invitation_id: int, request: Request, db: Session = Depends(get_db)):
    b, u, _, ip, device = ctx(request)
    return service.cancel_invitation(db,business_id=b,actor_id=u,invitation_id=invitation_id,ip_address=ip,device_info=device)


@router.get("/activity", response_model=APIResponse[ActivityListRead])
def activity(request: Request, limit: int = Query(100, ge=1, le=500), db: Session = Depends(get_db)):
    b, u, _, _, _ = ctx(request)
    return service.activity(db,business_id=b,actor_id=u,limit=limit)

# ============================================================
# BUSINESS DATA MIGRATION - VERSION 1
# Kept inside Business Administration instead of a new module.
# Supports CSV/XLSX preview, column mapping, validation and import.
# ============================================================

@router.get("/data-import/config", response_model=APIResponse)
def data_import_config(request: Request, db: Session = Depends(get_db)):
    b, u, _, _, _ = ctx(request)
    data_import_service.require_owner(db, business_id=b, actor_id=u)
    return data_import_service.config()


@router.post("/data-import/preview", response_model=APIResponse)
def data_import_preview(
    request: Request,
    import_type: str = Form(...),
    mapping: str | None = Form(default=None),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    b, u, _, _, _ = ctx(request)
    return data_import_service.preview(
        db,
        file=file,
        import_type=import_type,
        mapping_json=mapping,
        business_id=b,
        actor_id=u,
    )


@router.post("/data-import/confirm", response_model=APIResponse)
def data_import_confirm(
    request: Request,
    import_type: str = Form(...),
    mapping: str = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    b, u, _, ip, device = ctx(request)
    return data_import_service.confirm(
        db,
        file=file,
        import_type=import_type,
        mapping_json=mapping,
        business_id=b,
        actor_id=u,
        ip_address=ip,
        device_info=device,
    )



# ============================================================
# BUSINESS DATA EXPORT - VERSION 1
# Same Business Administration module; no additional DB model.
# ============================================================

@router.get("/data-export")
def data_export(
    request: Request,
    export_type: str = Query(...),
    format: str = Query("xlsx", pattern="^(csv|xlsx)$"),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    db: Session = Depends(get_db),
):
    b, u, _, ip, device = ctx(request)
    payload, filename, media_type, row_count = data_export_service.file_bytes(
        db,
        export_type=export_type,
        file_format=format,
        business_id=b,
        actor_id=u,
        start_date=start_date,
        end_date=end_date,
    )
    write_activity(
        db,
        business_id=b,
        business_user_id=u,
        module_type="BUSINESS_ADMIN",
        action_type="BUSINESS_DATA_EXPORTED",
        description=f"Exported {row_count} {export_type.upper()} rows as {format.upper()}.",
        ip_address=ip,
        device_info=device,
    )
    db.commit()
    return Response(
        content=payload,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-SMEGROW-Export-Rows": str(row_count),
        },
    )
