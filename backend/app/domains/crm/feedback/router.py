from fastapi import APIRouter,Depends,Query,Request
from sqlalchemy.orm import Session
from app.core.api_response import APIResponse
from app.core.session import get_db
from app.core.business_context import business_context, request_meta
from app.domains.crm.feedback.schema import FeedbackCreate,FeedbackListRead,FeedbackRead,FeedbackUpdate
from app.domains.crm.feedback.service import service
router=APIRouter(prefix="/feedbacks",tags=["Feedback"])
def c(r): b,u,_=business_context(r);ip,d=request_meta(r);return b,u,ip,d
@router.post("",response_model=APIResponse[FeedbackRead])
def create_feedback(payload:FeedbackCreate,request:Request,db:Session=Depends(get_db)): b,u,ip,d=c(request);return service.create(db,payload=payload,business_id=b,business_user_id=u,ip_address=ip,device_info=d)
@router.get("",response_model=APIResponse[FeedbackListRead])
def list_feedback(request:Request,skip:int=Query(0,ge=0),limit:int=Query(100,ge=1,le=500),rating:int|None=Query(None,ge=1,le=5),document_id:int|None=None,db:Session=Depends(get_db)): b,_,_,_=c(request);return service.list(db,business_id=b,skip=skip,limit=limit,rating=rating,document_id=document_id)
@router.get("/{feedback_id}",response_model=APIResponse[FeedbackRead])
def get_feedback(feedback_id:int,request:Request,db:Session=Depends(get_db)): b,_,_,_=c(request);return service.get(db,feedback_id=feedback_id,business_id=b)
@router.patch("/{feedback_id}",response_model=APIResponse[FeedbackRead])
def update_feedback(feedback_id:int,payload:FeedbackUpdate,request:Request,db:Session=Depends(get_db)): b,u,ip,d=c(request);return service.update(db,feedback_id=feedback_id,payload=payload,business_id=b,business_user_id=u,ip_address=ip,device_info=d)
@router.delete("/{feedback_id}",response_model=APIResponse[None])
def delete_feedback(feedback_id:int,request:Request,db:Session=Depends(get_db)): b,u,ip,d=c(request);return service.delete(db,feedback_id=feedback_id,business_id=b,business_user_id=u,ip_address=ip,device_info=d)
