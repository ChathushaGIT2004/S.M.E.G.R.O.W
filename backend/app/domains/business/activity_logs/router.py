from fastapi import APIRouter,Depends,Query,Request
from sqlalchemy.orm import Session
from app.core.api_response import APIResponse
from app.core.session import get_db
from app.core.business_context import business_context
from app.domains.business.activity_logs.schema import ActivityLogListRead,ActivityLogRead
from app.domains.business.activity_logs.service import service
router=APIRouter(prefix="/activity-logs",tags=["Activity Logs"])
@router.get("",response_model=APIResponse[ActivityLogListRead])
def list_logs(request:Request,skip:int=Query(0,ge=0),limit:int=Query(100,ge=1,le=500),module_type:str|None=None,action_type:str|None=None,business_user_id:int|None=None,db:Session=Depends(get_db)):
    b,_,_=business_context(request);return service.list(db,business_id=b,skip=skip,limit=limit,module_type=module_type,action_type=action_type,business_user_id=business_user_id)
@router.get("/{log_id}",response_model=APIResponse[ActivityLogRead])
def get_log(log_id:int,request:Request,db:Session=Depends(get_db)):
    b,_,_=business_context(request);return service.get(db,log_id=log_id,business_id=b)
