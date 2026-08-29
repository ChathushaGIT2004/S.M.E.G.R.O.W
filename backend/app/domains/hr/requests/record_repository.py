from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.models.request_log import EmployeeRequest


class EmployeeRequestRepository:
    def get_for_business(self,db:Session,*,request_id:int,business_id:int)->EmployeeRequest|None:
        return db.scalar(select(EmployeeRequest).where(EmployeeRequest.request_id==request_id,EmployeeRequest.business_id==business_id))

    def list_for_business(self,db:Session,*,business_id:int,skip:int,limit:int,status:str|None,requested_by:int|None,request_type:str|None)->list[EmployeeRequest]:
        stmt=select(EmployeeRequest).where(EmployeeRequest.business_id==business_id)
        if status: stmt=stmt.where(EmployeeRequest.status==status.upper())
        if requested_by is not None: stmt=stmt.where(EmployeeRequest.requested_by==requested_by)
        if request_type: stmt=stmt.where(EmployeeRequest.request_type==request_type)
        return list(db.scalars(stmt.order_by(EmployeeRequest.request_id.desc()).offset(skip).limit(limit)).all())

    def count_for_business(self,db:Session,*,business_id:int,status:str|None,requested_by:int|None,request_type:str|None)->int:
        stmt=select(func.count()).select_from(EmployeeRequest).where(EmployeeRequest.business_id==business_id)
        if status: stmt=stmt.where(EmployeeRequest.status==status.upper())
        if requested_by is not None: stmt=stmt.where(EmployeeRequest.requested_by==requested_by)
        if request_type: stmt=stmt.where(EmployeeRequest.request_type==request_type)
        return int(db.scalar(stmt) or 0)

repository=EmployeeRequestRepository()
