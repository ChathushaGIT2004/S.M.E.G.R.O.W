from fastapi import HTTPException
from app.core.api_response import APIResponse
from .repository import repository
from .schema import ActivityLogListRead,ActivityLogRead
class ActivityLogService:
    def get(self,db,*,log_id,business_id):
        e=repository.get_for_business(db,log_id=log_id,business_id=business_id)
        if e is None: raise HTTPException(status_code=404,detail="Activity log not found.")
        return APIResponse(success=True,message="Activity log retrieved successfully.",data=ActivityLogRead.model_validate(e),error=None)
    def list(self,db,*,business_id,skip,limit,module_type,action_type,business_user_id):
        items=repository.list_for_business(db,business_id=business_id,skip=skip,limit=limit,module_type=module_type,action_type=action_type,business_user_id=business_user_id);total=repository.count_for_business(db,business_id=business_id,module_type=module_type,action_type=action_type,business_user_id=business_user_id)
        return APIResponse(success=True,message="Activity logs retrieved successfully.",data=ActivityLogListRead(items=[ActivityLogRead.model_validate(x) for x in items],total=total,skip=skip,limit=limit),error=None)
service=ActivityLogService()
