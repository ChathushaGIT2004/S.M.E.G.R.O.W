from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session
from app.core.api_response import APIResponse
from app.core.session import get_db
from app.core.business_context import business_context, request_meta
from app.domains.finance.capital.schema import CapitalContributionCreate, CapitalContributionListRead, CapitalContributionRead
from app.domains.finance.capital.service import service
router=APIRouter(prefix="/capital",tags=["Capital"])
@router.post("",response_model=APIResponse[CapitalContributionRead])
def create_capital(payload:CapitalContributionCreate,request:Request,db:Session=Depends(get_db)):
    b,u,_=business_context(request);ip,d=request_meta(request);return service.create(db,payload=payload,business_id=b,business_user_id=u,ip_address=ip,device_info=d)
@router.get("",response_model=APIResponse[CapitalContributionListRead])
def list_capital(request:Request,db:Session=Depends(get_db)):
    b,_,_=business_context(request);return service.list(db,business_id=b)
