from datetime import date
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.core.api_response import APIResponse
from app.models.business_user import BusinessUser
from app.models.request_log import EmployeeRequest
from app.core.activity import write_activity
from app.domains.reporting.notifications.service import service as notification_service
from .record_repository import repository
from .record_schema import EmployeeRequestCreate,EmployeeRequestListRead,EmployeeRequestRead,EmployeeRequestReview,EmployeeRequestUpdate


class EmployeeRequestService:
    def _get(self,db:Session,*,request_id:int,business_id:int)->EmployeeRequest:
        entity=repository.get_for_business(db,request_id=request_id,business_id=business_id)
        if entity is None: raise HTTPException(status_code=404,detail="Employee request not found.")
        return entity

    def _require_owner(self,entity,actor_id,role):
        if role=="EMPLOYEE" and entity.requested_by!=actor_id: raise HTTPException(status_code=403,detail="Employees may only access their own requests.")

    def create(self,db:Session,*,payload:EmployeeRequestCreate,business_id:int,business_user_id:int,ip_address=None,device_info=None)->APIResponse:
        entity=EmployeeRequest(business_id=business_id,requested_by=business_user_id,**payload.model_dump(),status="PENDING")
        db.add(entity);db.flush()
        owner = db.scalar(select(BusinessUser).where(
            BusinessUser.business_id == business_id,
            func.upper(BusinessUser.role) == "OWNER",
            func.upper(BusinessUser.status) == "ACTIVE",
            BusinessUser.business_user_id != business_user_id,
        ).order_by(BusinessUser.is_primary_owner.desc(), BusinessUser.business_user_id.asc()))
        if owner is not None:
            notification_service.send_to_member(
                db, business_id=business_id, business_user_id=owner.business_user_id,
                notification_type="NEW_MEMBER_REQUEST", title="New Employee Request",
                message=f"A new {entity.request_type.replace('_',' ').title()} request was submitted: {entity.title}.",
                entity_type="ADMIN_REQUEST", entity_id=entity.request_id, severity="INFO",
            )
        write_activity(db,business_id=business_id,business_user_id=business_user_id,module_type="EMPLOYEE_REQUEST",action_type="REQUEST_CREATE",description="Employee request created.",entity_id=entity.request_id,new_value={"type":entity.request_type,"title":entity.title},ip_address=ip_address,device_info=device_info);db.commit();db.refresh(entity)
        return APIResponse(success=True,message="Employee request created successfully.",data=EmployeeRequestRead.model_validate(entity),error=None)

    def get(self,db:Session,*,request_id:int,business_id:int,actor_id:int,role:str)->APIResponse:
        entity=self._get(db,request_id=request_id,business_id=business_id);self._require_owner(entity,actor_id,role)
        return APIResponse(success=True,message="Employee request retrieved successfully.",data=EmployeeRequestRead.model_validate(entity),error=None)

    def list(self,db:Session,*,business_id:int,actor_id:int,role:str,skip:int,limit:int,status:str|None,requested_by:int|None,request_type:str|None)->APIResponse:
        if role=="EMPLOYEE": requested_by=actor_id
        items=repository.list_for_business(db,business_id=business_id,skip=skip,limit=limit,status=status,requested_by=requested_by,request_type=request_type)
        total=repository.count_for_business(db,business_id=business_id,status=status,requested_by=requested_by,request_type=request_type)
        return APIResponse(success=True,message="Employee requests retrieved successfully.",data=EmployeeRequestListRead(items=[EmployeeRequestRead.model_validate(x) for x in items],total=total,skip=skip,limit=limit),error=None)

    def update(self,db:Session,*,request_id:int,payload:EmployeeRequestUpdate,business_id:int,business_user_id:int,role:str,ip_address=None,device_info=None)->APIResponse:
        entity=self._get(db,request_id=request_id,business_id=business_id);self._require_owner(entity,business_user_id,role)
        if entity.status!="PENDING": raise HTTPException(status_code=400,detail="Only PENDING requests can be edited.")
        data=payload.model_dump(exclude_unset=True)
        start=data.get("start_date",entity.start_date);end=data.get("end_date",entity.end_date)
        if start and end and end<start: raise HTTPException(status_code=400,detail="end_date cannot be before start_date.")
        for f,v in data.items(): setattr(entity,f,v)
        write_activity(db,business_id=business_id,business_user_id=business_user_id,module_type="EMPLOYEE_REQUEST",action_type="REQUEST_UPDATE",description="Pending employee request updated.",entity_id=entity.request_id,new_value=data,ip_address=ip_address,device_info=device_info);db.commit();db.refresh(entity)
        return APIResponse(success=True,message="Employee request updated successfully.",data=EmployeeRequestRead.model_validate(entity),error=None)

    def review(self,db:Session,*,request_id:int,approved:bool,payload:EmployeeRequestReview,business_id:int,business_user_id:int,ip_address=None,device_info=None)->APIResponse:
        entity=self._get(db,request_id=request_id,business_id=business_id)
        if entity.status!="PENDING": raise HTTPException(status_code=400,detail="Only PENDING requests can be reviewed.")
        entity.status="APPROVED" if approved else "REJECTED";entity.reviewed_by=business_user_id;entity.reviewed_date=date.today();entity.review_notes=payload.review_notes
        action="REQUEST_APPROVE" if approved else "REQUEST_REJECT"
        notification_service.send_to_member(
            db,
            business_id=business_id,
            business_user_id=entity.requested_by,
            notification_type="REQUEST_DECISION",
            title=f"Request {entity.status.title()}",
            message=f"Your {entity.request_type.replace('_',' ').title()} request '{entity.title}' was {entity.status.lower()}." + (f" Note: {payload.review_notes}" if payload.review_notes else ""),
            entity_type="MEMBER_REQUEST",
            entity_id=entity.request_id,
            severity="INFO" if approved else "MEDIUM",
        )
        write_activity(db,business_id=business_id,business_user_id=business_user_id,module_type="EMPLOYEE_REQUEST",action_type=action,description=f"Employee request {entity.status.lower()}.",entity_id=entity.request_id,new_value={"status":entity.status,"notes":payload.review_notes},ip_address=ip_address,device_info=device_info);db.commit();db.refresh(entity)
        return APIResponse(success=True,message=f"Employee request {entity.status.lower()} successfully.",data=EmployeeRequestRead.model_validate(entity),error=None)

    def delete(self,db:Session,*,request_id:int,business_id:int,business_user_id:int,role:str,ip_address=None,device_info=None)->APIResponse:
        entity=self._get(db,request_id=request_id,business_id=business_id);self._require_owner(entity,business_user_id,role)
        if entity.status!="PENDING": raise HTTPException(status_code=400,detail="Only PENDING requests can be withdrawn.")
        write_activity(db,business_id=business_id,business_user_id=business_user_id,module_type="EMPLOYEE_REQUEST",action_type="REQUEST_WITHDRAW",description="Pending employee request withdrawn.",entity_id=entity.request_id,ip_address=ip_address,device_info=device_info);db.delete(entity);db.commit()
        return APIResponse(success=True,message="Employee request withdrawn successfully.",data=None,error=None)

service=EmployeeRequestService()
