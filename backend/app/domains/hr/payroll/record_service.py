from decimal import Decimal
from fastapi import HTTPException
from sqlalchemy.orm import Session
from app.core.api_response import APIResponse
from app.models.payroll import Payroll
from app.core.activity import write_activity
from app.domains.finance.transactions.service import service as transaction_service
from app.domains.accounting.core.service import accounting_service
from app.domains.reporting.notifications.service import service as notification_service
from .record_repository import repository
from .record_schema import PayrollCreate,PayrollListRead,PayrollPayRequest,PayrollRead,PayrollUpdate


class PayrollService:
    def _get(self,db:Session,*,payroll_id:int,business_id:int,actor_id:int|None=None,role:str|None=None,lock:bool=False)->Payroll:
        entity=repository.get_for_business(db,payroll_id=payroll_id,business_id=business_id,lock=lock)
        if entity is None: raise HTTPException(status_code=404,detail="Payroll record not found.")
        if role=="EMPLOYEE" and actor_id is not None and entity.business_user_id!=actor_id: raise HTTPException(status_code=403,detail="Employees may only view their own payroll records.")
        return entity

    def _total(self,p)->Decimal:
        gross=sum((Decimal(str(p.basic_pay or 0)),Decimal(str(p.overtime_pay or 0)),Decimal(str(p.attendance_pay or 0)),Decimal(str(p.bonus_pay or 0)),Decimal(str(p.commission_pay or 0))))
        total=gross-Decimal(str(p.deduction_pay or 0))
        if total<0: raise HTTPException(status_code=400,detail="Payroll deductions cannot exceed gross pay.")
        return total.quantize(Decimal("0.01"))

    def create(self,db:Session,*,payload:PayrollCreate,business_id:int,business_user_id:int,ip_address=None,device_info=None)->APIResponse:
        if repository.employee_for_business(db,business_user_id=payload.business_user_id,business_id=business_id) is None: raise HTTPException(status_code=400,detail="Employee does not belong to the active business.")
        entity=Payroll(business_id=business_id,**payload.model_dump(),total_pay=0,generated_by=business_user_id,status="DRAFT")
        entity.total_pay=self._total(entity);db.add(entity);db.flush()
        write_activity(db,business_id=business_id,business_user_id=business_user_id,module_type="PAYROLL",action_type="PAYROLL_CREATE",description="Draft payroll generated.",entity_id=entity.payroll_id,new_value={"employee":entity.business_user_id,"total":float(entity.total_pay)},ip_address=ip_address,device_info=device_info)
        db.commit();db.refresh(entity)
        return APIResponse(success=True,message="Payroll generated successfully.",data=PayrollRead.model_validate(entity),error=None)

    def get(self,db:Session,*,payroll_id:int,business_id:int,actor_id:int,role:str)->APIResponse:
        return APIResponse(success=True,message="Payroll retrieved successfully.",data=PayrollRead.model_validate(self._get(db,payroll_id=payroll_id,business_id=business_id,actor_id=actor_id,role=role)),error=None)

    def list(self,db:Session,*,business_id:int,actor_id:int,role:str,skip:int,limit:int,status:str|None,employee_id:int|None)->APIResponse:
        if role=="EMPLOYEE": employee_id=actor_id
        items=repository.list_for_business(db,business_id=business_id,skip=skip,limit=limit,status=status,employee_id=employee_id)
        total=repository.count_for_business(db,business_id=business_id,status=status,employee_id=employee_id)
        return APIResponse(success=True,message="Payroll records retrieved successfully.",data=PayrollListRead(items=[PayrollRead.model_validate(x) for x in items],total=total,skip=skip,limit=limit),error=None)

    def update(self,db:Session,*,payroll_id:int,payload:PayrollUpdate,business_id:int,business_user_id:int,ip_address=None,device_info=None)->APIResponse:
        entity=self._get(db,payroll_id=payroll_id,business_id=business_id)
        if entity.status!="DRAFT": raise HTTPException(status_code=400,detail="Only DRAFT payroll can be edited.")
        for f,v in payload.model_dump(exclude_unset=True).items(): setattr(entity,f,v)
        if entity.payperiod_end_date<entity.payperiod_start_date: raise HTTPException(status_code=400,detail="Invalid payroll period.")
        entity.total_pay=self._total(entity)
        write_activity(db,business_id=business_id,business_user_id=business_user_id,module_type="PAYROLL",action_type="PAYROLL_UPDATE",description="Draft payroll updated.",entity_id=entity.payroll_id,new_value={"total":float(entity.total_pay)},ip_address=ip_address,device_info=device_info)
        db.commit();db.refresh(entity)
        return APIResponse(success=True,message="Payroll updated successfully.",data=PayrollRead.model_validate(entity),error=None)

    def approve(self,db:Session,*,payroll_id:int,business_id:int,business_user_id:int,ip_address=None,device_info=None)->APIResponse:
        entity=self._get(db,payroll_id=payroll_id,business_id=business_id,lock=True)
        if entity.status!="DRAFT": raise HTTPException(status_code=400,detail="Only DRAFT payroll can be approved.")
        entity.total_pay=self._total(entity);entity.status="APPROVED";entity.approved_by=business_user_id
        settings=accounting_service.ensure_defaults(db,business_id=business_id,business_user_id=business_user_id)
        _,approval_journal=accounting_service.generate_event(db,business_id=business_id,business_user_id=business_user_id,source_type="PAYROLL",source_id=entity.payroll_id,event_type="PAYROLL_APPROVED",entry_date=entity.generated_date,description=f"Payroll approved: {entity.payperiod_start_date} - {entity.payperiod_end_date}",lines=[
            {"account_id":settings.payroll_expense_account_id,"debit_amount":entity.total_pay,"credit_amount":0,"description":"Payroll expense"},
            {"account_id":settings.payroll_payable_account_id,"debit_amount":0,"credit_amount":entity.total_pay,"description":"Payroll payable"},
        ],metadata={"payroll_id":entity.payroll_id,"employee_business_user_id":entity.business_user_id})
        notification_service.send_to_member(
            db, business_id=business_id, business_user_id=entity.business_user_id,
            notification_type="PAYROLL_APPROVED", title="Payroll Approved",
            message=f"Your payroll for {entity.payperiod_start_date} to {entity.payperiod_end_date} was approved. Upcoming amount: Rs. {entity.total_pay}.",
            entity_type="MEMBER_PAYROLL", entity_id=entity.payroll_id, severity="INFO",
        )
        write_activity(db,business_id=business_id,business_user_id=business_user_id,module_type="PAYROLL",action_type="PAYROLL_APPROVE",description="Payroll approved and accounting draft generated.",entity_id=entity.payroll_id,new_value={"accounting_journal_id":approval_journal.journal_id},ip_address=ip_address,device_info=device_info)
        db.commit();db.refresh(entity)
        return APIResponse(success=True,message="Payroll approved. Accounting draft is awaiting confirmation.",data=PayrollRead.model_validate(entity),error=None)

    def pay(self,db:Session,*,payroll_id:int,payload:PayrollPayRequest,business_id:int,business_user_id:int,ip_address=None,device_info=None)->APIResponse:
        entity=self._get(db,payroll_id=payroll_id,business_id=business_id,lock=True)
        if entity.status!="APPROVED": raise HTTPException(status_code=400,detail="Only APPROVED payroll can be paid.")
        transaction=transaction_service.create_entity(db,business_id=business_id,business_user_id=business_user_id,transaction_type="PAYROLL",transaction_date=payload.payment_date,transaction_method=payload.transaction_method,transaction_amount=entity.total_pay,transaction_purpose=f"Payroll {entity.payperiod_start_date} - {entity.payperiod_end_date}",reference_type="PAYROLL",reference_id=entity.payroll_id,description=payload.notes)
        entity.status="PAID";entity.payment_date=payload.payment_date;entity.paid_transaction_id=transaction.transaction_id
        settings=accounting_service.ensure_defaults(db,business_id=business_id,business_user_id=business_user_id)
        credit_account=accounting_service.account_for_method(settings,payload.transaction_method)
        _,journal=accounting_service.generate_event(db,business_id=business_id,business_user_id=business_user_id,source_type="FINANCIAL_TRANSACTION",source_id=transaction.transaction_id,event_type="PAYROLL_PAID",entry_date=payload.payment_date,description=f"Payroll paid: {entity.payperiod_start_date} - {entity.payperiod_end_date}",lines=[
            {"account_id":settings.payroll_payable_account_id,"debit_amount":entity.total_pay,"credit_amount":0,"description":"Clear payroll payable"},
            {"account_id":credit_account,"debit_amount":0,"credit_amount":entity.total_pay,"description":f"Payroll paid via {payload.transaction_method}"},
        ],metadata={"payroll_id":entity.payroll_id,"transaction_id":transaction.transaction_id})
        notification_service.send_to_member(
            db, business_id=business_id, business_user_id=entity.business_user_id,
            notification_type="PAYROLL_PAID", title="Payment Received",
            message=f"Payroll of Rs. {entity.total_pay} for {entity.payperiod_start_date} to {entity.payperiod_end_date} was recorded as paid on {payload.payment_date}.",
            entity_type="MEMBER_PAYROLL", entity_id=entity.payroll_id, severity="INFO",
        )
        write_activity(db,business_id=business_id,business_user_id=business_user_id,module_type="PAYROLL",action_type="PAYROLL_PAY",description="Payroll paid and accounting draft generated.",entity_id=entity.payroll_id,new_value={"transaction_id":transaction.transaction_id,"journal_id":journal.journal_id},ip_address=ip_address,device_info=device_info)
        db.commit();db.refresh(entity)
        return APIResponse(success=True,message="Payroll paid. Accounting draft is awaiting confirmation.",data=PayrollRead.model_validate(entity),error=None)

    def delete(self,db:Session,*,payroll_id:int,business_id:int,business_user_id:int,ip_address=None,device_info=None)->APIResponse:
        entity=self._get(db,payroll_id=payroll_id,business_id=business_id)
        if entity.status!="DRAFT": raise HTTPException(status_code=400,detail="Only DRAFT payroll can be deleted.")
        write_activity(db,business_id=business_id,business_user_id=business_user_id,module_type="PAYROLL",action_type="PAYROLL_DELETE",description="Draft payroll deleted.",entity_id=entity.payroll_id,ip_address=ip_address,device_info=device_info);db.delete(entity);db.commit()
        return APIResponse(success=True,message="Draft payroll deleted successfully.",data=None,error=None)

service=PayrollService()
