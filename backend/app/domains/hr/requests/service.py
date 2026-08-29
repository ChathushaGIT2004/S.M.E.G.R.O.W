from __future__ import annotations

from datetime import date

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.models.business_user import BusinessUser
from app.models.request_log import EmployeeRequest
from app.core.activity import write_activity
from app.domains.hr.requests.record_repository import repository
from app.domains.hr.requests.record_schema import (
    EmployeeRequestListRead,
    EmployeeRequestRead,
    EmployeeRequestReview,
)
from app.domains.hr.permissions import resolve_employee_permissions
from app.domains.hr.requests.schema import HRRequestCreate, HRRequestUpdate


class HRRequestService:
    def _get(self, db: Session, *, request_id: int, business_id: int) -> EmployeeRequest:
        entity = repository.get_for_business(db, request_id=request_id, business_id=business_id)
        if entity is None:
            raise HTTPException(status_code=404, detail="Employee request not found.")
        return entity

    @staticmethod
    def _can_review(db: Session, actor_id: int, role: str) -> bool:
        role = str(role).upper()
        if role in {"OWNER", "PARTNER", "ADMIN", "MANAGER"}:
            return True
        if role != "EMPLOYEE":
            return False
        actor = db.get(BusinessUser, actor_id)
        if actor is None:
            return False
        permissions = resolve_employee_permissions(
            actor.permission_profile,
            actor.permission_overrides,
        )
        return "HR_REQUESTS_REVIEW" in permissions

    def create(
        self,
        db: Session,
        *,
        payload: HRRequestCreate,
        business_id: int,
        business_user_id: int,
        ip_address=None,
        device_info=None,
    ) -> APIResponse:
        entity = EmployeeRequest(
            business_id=business_id,
            requested_by=business_user_id,
            requested_date=payload.requested_date,
            request_type=payload.request_type,
            title=payload.title,
            description=payload.description,
            start_date=payload.start_date,
            end_date=payload.end_date,
            requested_amount=payload.requested_amount,
            request_data=payload.request_data,
            status="PENDING",
        )
        db.add(entity); db.flush()
        write_activity(
            db,business_id=business_id,business_user_id=business_user_id,
            module_type="HR",action_type="HR_REQUEST_CREATE",
            description="HR employee request created.",entity_id=entity.request_id,
            new_value={"type":entity.request_type,"title":entity.title,"request_data":entity.request_data},
            ip_address=ip_address,device_info=device_info,
        )
        db.commit(); db.refresh(entity)
        return APIResponse(success=True,message="Employee request created successfully.",data=EmployeeRequestRead.model_validate(entity),error=None)

    def list(
        self,
        db: Session,
        *,
        business_id: int,
        actor_id: int,
        role: str,
        skip: int,
        limit: int,
        status: str | None,
        requested_by: int | None,
        request_type: str | None,
    ) -> APIResponse:
        if not self._can_review(db, actor_id, role):
            requested_by = actor_id
        items = repository.list_for_business(
            db,business_id=business_id,skip=skip,limit=limit,status=status,
            requested_by=requested_by,request_type=request_type,
        )
        total = repository.count_for_business(
            db,business_id=business_id,status=status,requested_by=requested_by,request_type=request_type,
        )
        return APIResponse(
            success=True,message="Employee requests retrieved successfully.",
            data=EmployeeRequestListRead(items=[EmployeeRequestRead.model_validate(x) for x in items],total=total,skip=skip,limit=limit),error=None,
        )

    def get(self, db: Session, *, request_id: int, business_id: int, actor_id: int, role: str) -> APIResponse:
        entity = self._get(db, request_id=request_id, business_id=business_id)
        if entity.requested_by != actor_id and not self._can_review(db, actor_id, role):
            raise HTTPException(status_code=403, detail="You may only access your own employee requests.")
        return APIResponse(success=True,message="Employee request retrieved successfully.",data=EmployeeRequestRead.model_validate(entity),error=None)

    def update(
        self,
        db: Session,
        *,
        request_id: int,
        payload: HRRequestUpdate,
        business_id: int,
        business_user_id: int,
        role: str,
        ip_address=None,
        device_info=None,
    ) -> APIResponse:
        entity = self._get(db, request_id=request_id, business_id=business_id)
        if entity.requested_by != business_user_id:
            raise HTTPException(status_code=403, detail="Only the requester may edit this request.")
        if entity.status != "PENDING":
            raise HTTPException(status_code=400, detail="Only PENDING requests can be edited.")
        changes = payload.model_dump(exclude_unset=True, mode="json")
        start = changes.get("start_date", entity.start_date)
        end = changes.get("end_date", entity.end_date)
        if isinstance(start, str): start = date.fromisoformat(start)
        if isinstance(end, str): end = date.fromisoformat(end)
        if start and end and end < start:
            raise HTTPException(status_code=400, detail="end_date cannot be before start_date.")
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(entity, field, value)
        write_activity(
            db,business_id=business_id,business_user_id=business_user_id,module_type="HR",
            action_type="HR_REQUEST_UPDATE",description="Pending HR request updated.",entity_id=entity.request_id,
            new_value=changes,ip_address=ip_address,device_info=device_info,
        )
        db.commit(); db.refresh(entity)
        return APIResponse(success=True,message="Employee request updated successfully.",data=EmployeeRequestRead.model_validate(entity),error=None)

    def review(
        self,
        db: Session,
        *,
        request_id: int,
        approved: bool,
        payload: EmployeeRequestReview,
        business_id: int,
        business_user_id: int,
        role: str,
        ip_address=None,
        device_info=None,
    ) -> APIResponse:
        if not self._can_review(db, business_user_id, role):
            raise HTTPException(status_code=403, detail="HR request review permission is required.")
        entity = self._get(db, request_id=request_id, business_id=business_id)
        if entity.requested_by == business_user_id:
            raise HTTPException(status_code=400, detail="An employee cannot review their own request.")
        if entity.status != "PENDING":
            raise HTTPException(status_code=400, detail="Only PENDING requests can be reviewed.")
        entity.status = "APPROVED" if approved else "REJECTED"
        entity.reviewed_by = business_user_id
        entity.reviewed_date = date.today()
        entity.review_notes = payload.review_notes
        write_activity(
            db,business_id=business_id,business_user_id=business_user_id,module_type="HR",
            action_type="HR_REQUEST_APPROVE" if approved else "HR_REQUEST_REJECT",
            description=f"HR request {entity.status.lower()}.",entity_id=entity.request_id,
            new_value={"status":entity.status,"notes":payload.review_notes},ip_address=ip_address,device_info=device_info,
        )
        db.commit(); db.refresh(entity)
        return APIResponse(success=True,message=f"Employee request {entity.status.lower()} successfully.",data=EmployeeRequestRead.model_validate(entity),error=None)

    def approve(self, db: Session, **kwargs) -> APIResponse:
        return self.review(db, approved=True, **kwargs)

    def reject(self, db: Session, **kwargs) -> APIResponse:
        return self.review(db, approved=False, **kwargs)

    def withdraw(
        self,
        db: Session,
        *,
        request_id: int,
        business_id: int,
        business_user_id: int,
        role: str,
        ip_address=None,
        device_info=None,
    ) -> APIResponse:
        entity = self._get(db, request_id=request_id, business_id=business_id)
        if entity.requested_by != business_user_id:
            raise HTTPException(status_code=403, detail="Only the requester may withdraw this request.")
        if entity.status != "PENDING":
            raise HTTPException(status_code=400, detail="Only PENDING requests can be withdrawn.")
        write_activity(
            db,business_id=business_id,business_user_id=business_user_id,module_type="HR",
            action_type="HR_REQUEST_WITHDRAW",description="Pending HR request withdrawn.",entity_id=entity.request_id,
            ip_address=ip_address,device_info=device_info,
        )
        db.delete(entity); db.commit()
        return APIResponse(success=True,message="Employee request withdrawn successfully.",data=None,error=None)


service = HRRequestService()
