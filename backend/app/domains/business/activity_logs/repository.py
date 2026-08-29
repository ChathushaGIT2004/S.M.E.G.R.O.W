from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from app.models.activity_log import ActivityLog
from app.models.business_user import BusinessUser

class ActivityLogRepository:
    def _scope(self,business_id:int):
        return or_(ActivityLog.business_id==business_id,BusinessUser.business_id==business_id)
    def get_for_business(self,db:Session,*,log_id:int,business_id:int)->ActivityLog|None:
        return db.scalar(select(ActivityLog).outerjoin(BusinessUser,ActivityLog.business_user_id==BusinessUser.business_user_id).where(ActivityLog.log_id==log_id,self._scope(business_id)))
    def list_for_business(self,db:Session,*,business_id:int,skip:int,limit:int,module_type:str|None,action_type:str|None,business_user_id:int|None)->list[ActivityLog]:
        stmt=select(ActivityLog).outerjoin(BusinessUser,ActivityLog.business_user_id==BusinessUser.business_user_id).where(self._scope(business_id))
        if module_type: stmt=stmt.where(ActivityLog.module_type==module_type.upper())
        if action_type: stmt=stmt.where(ActivityLog.action_type==action_type.upper())
        if business_user_id is not None: stmt=stmt.where(ActivityLog.business_user_id==business_user_id)
        return list(db.scalars(stmt.order_by(ActivityLog.log_id.desc()).offset(skip).limit(limit)).all())
    def count_for_business(self,db:Session,*,business_id:int,module_type:str|None,action_type:str|None,business_user_id:int|None)->int:
        stmt=select(func.count(ActivityLog.log_id)).outerjoin(BusinessUser,ActivityLog.business_user_id==BusinessUser.business_user_id).where(self._scope(business_id))
        if module_type: stmt=stmt.where(ActivityLog.module_type==module_type.upper())
        if action_type: stmt=stmt.where(ActivityLog.action_type==action_type.upper())
        if business_user_id is not None: stmt=stmt.where(ActivityLog.business_user_id==business_user_id)
        return int(db.scalar(stmt) or 0)
repository=ActivityLogRepository()
