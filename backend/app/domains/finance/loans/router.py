from fastapi import APIRouter,Depends,Request
from sqlalchemy.orm import Session
from app.core.api_response import APIResponse
from app.core.session import get_db
from app.core.business_context import business_context, request_meta
from app.domains.finance.loans.schema import LoanCreate,LoanListRead,LoanPaymentCreate,LoanRead
from app.domains.finance.loans.service import service
router=APIRouter(prefix="/loans",tags=["Loans"])
def ctx(r): b,u,_=business_context(r);ip,d=request_meta(r);return b,u,ip,d
@router.post("",response_model=APIResponse[LoanRead])
def create_loan(payload:LoanCreate,request:Request,db:Session=Depends(get_db)): b,u,ip,d=ctx(request);return service.create(db,payload=payload,business_id=b,business_user_id=u,ip_address=ip,device_info=d)
@router.get("",response_model=APIResponse[LoanListRead])
def list_loans(request:Request,status:str|None=None,db:Session=Depends(get_db)): b,_,_=business_context(request);return service.list(db,business_id=b,status=status)
@router.get("/{loan_id}",response_model=APIResponse[LoanRead])
def get_loan(loan_id:int,request:Request,db:Session=Depends(get_db)): b,_,_=business_context(request);return service.get(db,loan_id=loan_id,business_id=b)
@router.post("/{loan_id}/payments",response_model=APIResponse[LoanRead])
def pay_loan(loan_id:int,payload:LoanPaymentCreate,request:Request,db:Session=Depends(get_db)): b,u,ip,d=ctx(request);return service.pay(db,loan_id=loan_id,payload=payload,business_id=b,business_user_id=u,ip_address=ip,device_info=d)
