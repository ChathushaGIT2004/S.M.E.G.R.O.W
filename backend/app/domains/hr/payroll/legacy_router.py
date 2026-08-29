from fastapi import APIRouter,Depends,Query,Request
from sqlalchemy.orm import Session
from app.core.api_response import APIResponse
from app.core.session import get_db
from app.core.business_context import business_context, request_meta
from app.domains.hr.payroll.record_schema import PayrollCreate,PayrollListRead,PayrollPayRequest,PayrollRead,PayrollUpdate
from app.domains.hr.payroll.record_service import service

router=APIRouter(prefix="/payrolls",tags=["Payroll"])

def ctx(request):
    b,u,r=business_context(request);ip,d=request_meta(request);return b,u,r,ip,d

@router.post("",response_model=APIResponse[PayrollRead])
def create_payroll(payload:PayrollCreate,request:Request,db:Session=Depends(get_db)):
    b,u,_,ip,d=ctx(request);return service.create(db,payload=payload,business_id=b,business_user_id=u,ip_address=ip,device_info=d)

@router.get("",response_model=APIResponse[PayrollListRead])
def list_payrolls(request:Request,skip:int=Query(0,ge=0),limit:int=Query(100,ge=1,le=500),status:str|None=None,employee_id:int|None=None,db:Session=Depends(get_db)):
    b,u,r,_,_=ctx(request);return service.list(db,business_id=b,actor_id=u,role=r,skip=skip,limit=limit,status=status,employee_id=employee_id)

@router.get("/{payroll_id}",response_model=APIResponse[PayrollRead])
def get_payroll(payroll_id:int,request:Request,db:Session=Depends(get_db)):
    b,u,r,_,_=ctx(request);return service.get(db,payroll_id=payroll_id,business_id=b,actor_id=u,role=r)

@router.patch("/{payroll_id}",response_model=APIResponse[PayrollRead])
def update_payroll(payroll_id:int,payload:PayrollUpdate,request:Request,db:Session=Depends(get_db)):
    b,u,_,ip,d=ctx(request);return service.update(db,payroll_id=payroll_id,payload=payload,business_id=b,business_user_id=u,ip_address=ip,device_info=d)

@router.post("/{payroll_id}/approve",response_model=APIResponse[PayrollRead])
def approve_payroll(payroll_id:int,request:Request,db:Session=Depends(get_db)):
    b,u,_,ip,d=ctx(request);return service.approve(db,payroll_id=payroll_id,business_id=b,business_user_id=u,ip_address=ip,device_info=d)

@router.post("/{payroll_id}/pay",response_model=APIResponse[PayrollRead])
def pay_payroll(payroll_id:int,payload:PayrollPayRequest,request:Request,db:Session=Depends(get_db)):
    b,u,_,ip,d=ctx(request);return service.pay(db,payroll_id=payroll_id,payload=payload,business_id=b,business_user_id=u,ip_address=ip,device_info=d)

@router.delete("/{payroll_id}",response_model=APIResponse[None])
def delete_payroll(payroll_id:int,request:Request,db:Session=Depends(get_db)):
    b,u,_,ip,d=ctx(request);return service.delete(db,payroll_id=payroll_id,business_id=b,business_user_id=u,ip_address=ip,device_info=d)
