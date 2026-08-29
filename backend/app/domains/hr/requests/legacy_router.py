from fastapi import APIRouter,Depends,Query,Request
from sqlalchemy.orm import Session
from app.core.api_response import APIResponse
from app.core.session import get_db
from app.core.business_context import business_context, request_meta
from app.domains.hr.requests.record_schema import EmployeeRequestCreate,EmployeeRequestListRead,EmployeeRequestRead,EmployeeRequestReview,EmployeeRequestUpdate
from app.domains.hr.requests.record_service import service

router=APIRouter(prefix="/employee-requests",tags=["Employee Requests"])

def ctx(request):
    b,u,r=business_context(request);ip,d=request_meta(request);return b,u,r,ip,d

@router.post("",response_model=APIResponse[EmployeeRequestRead])
def create_request(payload:EmployeeRequestCreate,request:Request,db:Session=Depends(get_db)):
    b,u,_,ip,d=ctx(request);return service.create(db,payload=payload,business_id=b,business_user_id=u,ip_address=ip,device_info=d)
@router.get("",response_model=APIResponse[EmployeeRequestListRead])
def list_requests(request:Request,skip:int=Query(0,ge=0),limit:int=Query(100,ge=1,le=500),status:str|None=None,requested_by:int|None=None,request_type:str|None=None,db:Session=Depends(get_db)):
    b,u,r,_,_=ctx(request);return service.list(db,business_id=b,actor_id=u,role=r,skip=skip,limit=limit,status=status,requested_by=requested_by,request_type=request_type)
@router.get("/{request_id}",response_model=APIResponse[EmployeeRequestRead])
def get_request(request_id:int,request:Request,db:Session=Depends(get_db)):
    b,u,r,_,_=ctx(request);return service.get(db,request_id=request_id,business_id=b,actor_id=u,role=r)
@router.patch("/{request_id}",response_model=APIResponse[EmployeeRequestRead])
def update_request(request_id:int,payload:EmployeeRequestUpdate,request:Request,db:Session=Depends(get_db)):
    b,u,r,ip,d=ctx(request);return service.update(db,request_id=request_id,payload=payload,business_id=b,business_user_id=u,role=r,ip_address=ip,device_info=d)
@router.post("/{request_id}/approve",response_model=APIResponse[EmployeeRequestRead])
def approve_request(request_id:int,payload:EmployeeRequestReview,request:Request,db:Session=Depends(get_db)):
    b,u,_,ip,d=ctx(request);return service.review(db,request_id=request_id,approved=True,payload=payload,business_id=b,business_user_id=u,ip_address=ip,device_info=d)
@router.post("/{request_id}/reject",response_model=APIResponse[EmployeeRequestRead])
def reject_request(request_id:int,payload:EmployeeRequestReview,request:Request,db:Session=Depends(get_db)):
    b,u,_,ip,d=ctx(request);return service.review(db,request_id=request_id,approved=False,payload=payload,business_id=b,business_user_id=u,ip_address=ip,device_info=d)
@router.delete("/{request_id}",response_model=APIResponse[None])
def withdraw_request(request_id:int,request:Request,db:Session=Depends(get_db)):
    b,u,r,ip,d=ctx(request);return service.delete(db,request_id=request_id,business_id=b,business_user_id=u,role=r,ip_address=ip,device_info=d)
