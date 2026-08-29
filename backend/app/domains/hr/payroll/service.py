from __future__ import annotations

from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.models.payroll import Payroll
from app.core.activity import write_activity
from app.domains.hr.payroll.calculator import calculate_payroll
from app.domains.hr.payroll.repository import repository
from app.domains.hr.payroll.schema import HRPayrollGenerateRequest, PayrollCalculationRead
from app.domains.hr.payroll.record_schema import PayrollPayRequest, PayrollRead
from app.domains.hr.payroll.record_service import service as payroll_service


class HRPayrollService:
    def preview(
        self,
        db: Session,
        *,
        payload: HRPayrollGenerateRequest,
        business_id: int,
    ) -> APIResponse:
        employee = repository.employee(
            db,
            business_id=business_id,
            business_user_id=payload.business_user_id,
        )
        if employee is None:
            raise HTTPException(status_code=404, detail="Employee not found.")
        if str(employee.status).upper() != "ACTIVE":
            raise HTTPException(status_code=400, detail="Payroll can only be generated for an active employee.")

        overtime_hours = payload.overtime_hours
        if overtime_hours is None and payload.use_approved_overtime_requests:
            overtime_hours = repository.approved_overtime_hours(
                db,
                business_id=business_id,
                business_user_id=payload.business_user_id,
                start_date=payload.payperiod_start_date,
                end_date=payload.payperiod_end_date,
            )
        overtime_hours = Decimal(str(overtime_hours or 0))

        try:
            result = calculate_payroll(
                role_data=dict(employee.role_data or {}),
                units_worked=payload.units_worked,
                overtime_hours=overtime_hours,
                manual_bonus_pay=payload.bonus_pay,
                commission_pay=payload.commission_pay,
                deduction_pay=payload.deduction_pay,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        return APIResponse(
            success=True,
            message="Payroll preview calculated successfully.",
            data=PayrollCalculationRead(
                pay_type=result["pay_type"],
                units_worked=result["units_worked"],
                overtime_hours=result["overtime_hours"],
                basic_pay=result["basic_pay"],
                overtime_pay=result["overtime_pay"],
                attendance_pay=result["attendance_pay"],
                allowance_pay=result["allowance_pay"],
                manual_bonus_pay=result["manual_bonus_pay"],
                commission_pay=result["commission_pay"],
                deduction_pay=result["deduction_pay"],
                gross_pay=result["gross_pay"],
                total_pay=result["total_pay"],
                source=result["source"],
            ),
            error=None,
        )

    def generate(
        self,
        db: Session,
        *,
        payload: HRPayrollGenerateRequest,
        business_id: int,
        actor_id: int,
        ip_address=None,
        device_info=None,
    ) -> APIResponse:
        employee = repository.employee(
            db,
            business_id=business_id,
            business_user_id=payload.business_user_id,
        )
        if employee is None:
            raise HTTPException(status_code=404, detail="Employee not found.")
        if str(employee.status).upper() != "ACTIVE":
            raise HTTPException(status_code=400, detail="Payroll can only be generated for an active employee.")

        overtime_hours = payload.overtime_hours
        overtime_source = "MANUAL"
        if overtime_hours is None and payload.use_approved_overtime_requests:
            overtime_hours = repository.approved_overtime_hours(
                db,
                business_id=business_id,
                business_user_id=payload.business_user_id,
                start_date=payload.payperiod_start_date,
                end_date=payload.payperiod_end_date,
            )
            overtime_source = "APPROVED_HR_REQUESTS"
        overtime_hours = Decimal(str(overtime_hours or 0))

        try:
            result = calculate_payroll(
                role_data=dict(employee.role_data or {}),
                units_worked=payload.units_worked,
                overtime_hours=overtime_hours,
                manual_bonus_pay=payload.bonus_pay,
                commission_pay=payload.commission_pay,
                deduction_pay=payload.deduction_pay,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        snapshot = {
            "engine": "HR_PAYROLL_V1",
            "employment_type": employee.employment_type,
            "permission_profile": employee.permission_profile,
            "pay_type": result["pay_type"],
            "units_worked": str(result["units_worked"]) if result["units_worked"] is not None else None,
            "overtime_hours": str(result["overtime_hours"]),
            "overtime_source": overtime_source,
            "allowance_pay": str(result["allowance_pay"]),
            "manual_bonus_pay": str(result["manual_bonus_pay"]),
            "gross_pay": str(result["gross_pay"]),
            "source_config": result["source"],
        }

        payroll = Payroll(
            business_id=business_id,
            business_user_id=payload.business_user_id,
            payperiod_start_date=payload.payperiod_start_date,
            payperiod_end_date=payload.payperiod_end_date,
            basic_pay=result["basic_pay"],
            overtime_pay=result["overtime_pay"],
            attendance_pay=result["attendance_pay"],
            # Existing bonus field includes non-attendance allowances + manual bonus.
            bonus_pay=result["combined_bonus_pay"],
            commission_pay=result["commission_pay"],
            deduction_pay=result["deduction_pay"],
            total_pay=result["total_pay"],
            payroll_data=snapshot,
            generated_by=actor_id,
            generated_date=payload.generated_date,
            status="DRAFT",
        )
        repository.create_payroll(db, payroll)

        write_activity(
            db,
            business_id=business_id,
            business_user_id=actor_id,
            module_type="HR",
            action_type="HR_PAYROLL_GENERATE",
            description="Payroll draft generated from employee role_data.",
            entity_id=payroll.payroll_id,
            new_value={
                "employee_business_user_id": payload.business_user_id,
                "total_pay": float(result["total_pay"]),
                "pay_type": result["pay_type"],
            },
            ip_address=ip_address,
            device_info=device_info,
        )
        db.commit(); db.refresh(payroll)
        return APIResponse(
            success=True,
            message="HR payroll draft generated successfully.",
            data=PayrollRead.model_validate(payroll),
            error=None,
        )

    def list(self, db: Session, **kwargs) -> APIResponse:
        return payroll_service.list(db, **kwargs)

    def get(self, db: Session, **kwargs) -> APIResponse:
        return payroll_service.get(db, **kwargs)

    def approve(self, db: Session, **kwargs) -> APIResponse:
        return payroll_service.approve(db, **kwargs)

    def pay(self, db: Session, *, payload: PayrollPayRequest, **kwargs) -> APIResponse:
        return payroll_service.pay(db, payload=payload, **kwargs)


service = HRPayrollService()
