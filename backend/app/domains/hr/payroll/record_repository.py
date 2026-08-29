from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.models.business_user import BusinessUser
from app.models.payroll import Payroll


class PayrollRepository:
    def employee_for_business(self, db:Session, *, business_user_id:int,business_id:int)->BusinessUser|None:
        return db.scalar(select(BusinessUser).where(BusinessUser.business_user_id==business_user_id,BusinessUser.business_id==business_id,BusinessUser.status.ilike("active")))

    def get_for_business(self,db:Session,*,payroll_id:int,business_id:int,lock:bool=False)->Payroll|None:
        stmt=select(Payroll).where(Payroll.payroll_id==payroll_id,Payroll.business_id==business_id)
        if lock: stmt=stmt.with_for_update()
        return db.scalar(stmt)

    def list_for_business(self,db:Session,*,business_id:int,skip:int,limit:int,status:str|None,employee_id:int|None)->list[Payroll]:
        stmt=select(Payroll).where(Payroll.business_id==business_id)
        if status: stmt=stmt.where(Payroll.status==status.upper())
        if employee_id is not None: stmt=stmt.where(Payroll.business_user_id==employee_id)
        return list(db.scalars(stmt.order_by(Payroll.payperiod_end_date.desc(),Payroll.payroll_id.desc()).offset(skip).limit(limit)).all())

    def count_for_business(self,db:Session,*,business_id:int,status:str|None,employee_id:int|None)->int:
        stmt=select(func.count()).select_from(Payroll).where(Payroll.business_id==business_id)
        if status: stmt=stmt.where(Payroll.status==status.upper())
        if employee_id is not None: stmt=stmt.where(Payroll.business_user_id==employee_id)
        return int(db.scalar(stmt) or 0)

repository=PayrollRepository()
