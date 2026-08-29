from __future__ import annotations

from copy import deepcopy
from datetime import date, datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.models.business import Business
from app.models.business_user import BusinessUser
from app.domains.identity.authentication.email_service import email_service
from app.core.activity import write_activity
from app.domains.hr.constants import (
    BUSINESS_ROLES,
    EMPLOYMENT_TYPE_DEFAULTS,
    EMPLOYMENT_TYPES,
    PAY_TYPES,
)
from app.domains.hr.employees.mapper import build_role_data
from app.domains.hr.employees.repository import repository
from app.domains.hr.employees.schema import (
    EmployeeCompensationUpdate,
    EmployeeCreate,
    EmployeeCreateResult,
    EmployeeListRead,
    EmployeePermissionUpdate,
    EmployeeRead,
    EmployeeResignRequest,
    EmployeeStatusRequest,
    EmployeeUpdate,
    HRConfigRead,
)
from app.domains.hr.permissions import (
    ASSIGNABLE_EMPLOYEE_PERMISSIONS,
    normalize_overrides,
    permission_profile_catalog,
    resolve_employee_permissions,
)


class EmployeeService:
    @staticmethod
    def _employee_read(db: Session, employee: BusinessUser) -> EmployeeRead:
        user = repository.employee_user(db, employee)
        if user is None:
            raise HTTPException(status_code=500, detail="Employee user account is missing.")

        overrides = dict(employee.permission_overrides or {})
        effective = resolve_employee_permissions(employee.permission_profile, overrides)

        return EmployeeRead(
            business_user_id=employee.business_user_id,
            user_id=employee.user_id,
            business_id=employee.business_id,
            name=user.name,
            email=user.email,
            phone=getattr(user, "phone", None),
            nic=user.nic,
            dob=user.dob,
            bank_acc_no=user.bank_acc_no,
            role=str(employee.role).upper(),
            employment_type=employee.employment_type,
            permission_profile=employee.permission_profile,
            role_data=dict(employee.role_data or {}),
            permission_overrides=overrides,
            effective_permissions=sorted(effective),
            joined_date=employee.joined_date,
            resigned_date=employee.resigned_date,
            status=str(employee.status).upper(),
            created_at=employee.created_at,
            updated_at=employee.updated_at,
        )

    def config(self) -> APIResponse:
        return APIResponse(
            success=True,
            message="HR employee configuration retrieved successfully.",
            data=HRConfigRead(
                business_roles=list(BUSINESS_ROLES),
                employment_types=list(EMPLOYMENT_TYPES),
                employment_type_defaults=EMPLOYMENT_TYPE_DEFAULTS,
                pay_types=list(PAY_TYPES),
                permission_profiles=permission_profile_catalog(),
                assignable_permissions=sorted(ASSIGNABLE_EMPLOYEE_PERMISSIONS),
            ),
            error=None,
        )

    def create(
        self,
        db: Session,
        *,
        payload: EmployeeCreate,
        business_id: int,
        actor_id: int,
        ip_address=None,
        device_info=None,
    ) -> APIResponse:
        try:
            normalized_overrides = normalize_overrides(payload.permission_overrides)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        user = repository.get_user_by_email(db, str(payload.email))
        created_user = False

        if user is None:
            user = repository.create_user(
                db,
                name=payload.name.strip(),
                email=str(payload.email).lower(),
                phone=payload.phone,
                nic=payload.nic,
                dob=payload.dob,
                bank_acc_no=payload.bank_acc_no,
                status="ACTIVE",
            )
            created_user = True
        else:
            if str(user.status).upper() != "ACTIVE":
                raise HTTPException(status_code=409, detail="Existing user account is inactive.")

        existing = repository.membership_for_user(
            db,
            business_id=business_id,
            user_id=user.user_id,
        )
        if existing is not None:
            raise HTTPException(
                status_code=409,
                detail="This user already has a role in the active business.",
            )

        role_data = build_role_data(payload)
        employee = BusinessUser(
            user_id=user.user_id,
            business_id=business_id,
            role="EMPLOYEE",
            accepted_at=datetime.now(timezone.utc),
            employment_type=payload.employment_type,
            permission_profile=payload.permission_profile,
            role_data=role_data,
            permission_overrides=normalized_overrides,
            joined_date=payload.joined_date,
            resigned_date=None,
            status="ACTIVE",
        )
        db.add(employee)
        db.flush()

        # Generate stable business-scoped employee code after PK allocation.
        data = deepcopy(employee.role_data or {})
        employment = dict(data.get("employment") or {})
        if not employment.get("employee_code"):
            employment["employee_code"] = (
                f"EMP-{business_id:04d}-{employee.business_user_id:05d}"
            )
        data["employment"] = employment
        employee.role_data = data

        write_activity(
            db,
            business_id=business_id,
            business_user_id=actor_id,
            module_type="HR",
            action_type="EMPLOYEE_CREATE",
            description="Employee business access created.",
            entity_id=employee.business_user_id,
            new_value={
                "user_id": user.user_id,
                "email": user.email,
                "employment_type": employee.employment_type,
                "permission_profile": employee.permission_profile,
                "created_user": created_user,
            },
            ip_address=ip_address,
            device_info=device_info,
        )
        db.commit()
        db.refresh(employee)

        invitation_sent = False
        invitation_message = (
            "Employee can sign in using the Email Verification login option."
        )
        if payload.send_invitation:
            business = db.get(Business, business_id)
            try:
                email_service.send_employee_invitation(
                    to_email=user.email,
                    employee_name=user.name,
                    business_name=business.name if business else None,
                )
                invitation_sent = True
                invitation_message = "Employee invitation email sent successfully."
            except Exception:
                # Employee creation must not be rolled back because SMTP is unavailable.
                invitation_message = (
                    "Employee created, but invitation email could not be sent. "
                    "They can still use Email Verification login with their email address."
                )

        return APIResponse(
            success=True,
            message="Employee created successfully.",
            data=EmployeeCreateResult(
                employee=self._employee_read(db, employee),
                invitation_sent=invitation_sent,
                login_email=user.email,
                message=invitation_message,
            ),
            error=None,
        )

    def get(self, db: Session, *, business_id: int, business_user_id: int) -> APIResponse:
        employee = repository.get_employee(
            db,
            business_id=business_id,
            business_user_id=business_user_id,
        )
        if employee is None:
            raise HTTPException(status_code=404, detail="Employee not found.")
        return APIResponse(
            success=True,
            message="Employee retrieved successfully.",
            data=self._employee_read(db, employee),
            error=None,
        )

    def me(self, db: Session, *, business_id: int, business_user_id: int) -> APIResponse:
        return self.get(
            db,
            business_id=business_id,
            business_user_id=business_user_id,
        )

    def list(
        self,
        db: Session,
        *,
        business_id: int,
        skip: int,
        limit: int,
        status: str | None,
        employment_type: str | None,
        permission_profile: str | None,
        search: str | None,
    ) -> APIResponse:
        rows = repository.list_employees(
            db,
            business_id=business_id,
            skip=skip,
            limit=limit,
            status=status,
            employment_type=employment_type,
            permission_profile=permission_profile,
            search=search,
        )
        total = repository.count_employees(
            db,
            business_id=business_id,
            status=status,
            employment_type=employment_type,
            permission_profile=permission_profile,
            search=search,
        )
        items = [self._employee_read(db, employee) for employee, _user in rows]
        return APIResponse(
            success=True,
            message="Employees retrieved successfully.",
            data=EmployeeListRead(items=items, total=total, skip=skip, limit=limit),
            error=None,
        )

    def update(
        self,
        db: Session,
        *,
        business_id: int,
        business_user_id: int,
        actor_id: int,
        payload: EmployeeUpdate,
        ip_address=None,
        device_info=None,
    ) -> APIResponse:
        employee = repository.get_employee(
            db,
            business_id=business_id,
            business_user_id=business_user_id,
        )
        if employee is None:
            raise HTTPException(status_code=404, detail="Employee not found.")

        changes = payload.model_dump(exclude_unset=True, mode="json")
        if "employment_type" in changes:
            employee.employment_type = changes.pop("employment_type")

        role_data = deepcopy(employee.role_data or {})
        employment = dict(role_data.get("employment") or {})
        for key in ("designation", "department", "notes"):
            if key in changes:
                employment[key] = changes.pop(key)
        role_data["employment"] = employment

        if "working" in changes and changes["working"] is not None:
            role_data["working"] = changes.pop("working")

        employee.role_data = role_data

        write_activity(
            db,
            business_id=business_id,
            business_user_id=actor_id,
            module_type="HR",
            action_type="EMPLOYEE_UPDATE",
            description="Employee employment profile updated.",
            entity_id=employee.business_user_id,
            new_value=payload.model_dump(exclude_unset=True, mode="json"),
            ip_address=ip_address,
            device_info=device_info,
        )
        db.commit()
        db.refresh(employee)
        return APIResponse(
            success=True,
            message="Employee updated successfully.",
            data=self._employee_read(db, employee),
            error=None,
        )

    def update_compensation(
        self,
        db: Session,
        *,
        business_id: int,
        business_user_id: int,
        actor_id: int,
        payload: EmployeeCompensationUpdate,
        ip_address=None,
        device_info=None,
    ) -> APIResponse:
        employee = repository.get_employee(
            db,
            business_id=business_id,
            business_user_id=business_user_id,
        )
        if employee is None:
            raise HTTPException(status_code=404, detail="Employee not found.")

        data = deepcopy(employee.role_data or {})
        data["salary"] = payload.salary.model_dump(mode="json")
        data["overtime"] = payload.overtime.model_dump(mode="json")
        data["allowances"] = payload.allowances.model_dump(mode="json")
        employee.role_data = data

        write_activity(
            db,
            business_id=business_id,
            business_user_id=actor_id,
            module_type="HR",
            action_type="EMPLOYEE_COMPENSATION_UPDATE",
            description="Employee compensation configuration updated.",
            entity_id=employee.business_user_id,
            new_value={
                "pay_type": data["salary"].get("pay_type"),
                "overtime_enabled": data["overtime"].get("enabled"),
            },
            ip_address=ip_address,
            device_info=device_info,
        )
        db.commit()
        db.refresh(employee)
        return APIResponse(
            success=True,
            message="Employee compensation updated successfully.",
            data=self._employee_read(db, employee),
            error=None,
        )

    def update_permissions(
        self,
        db: Session,
        *,
        business_id: int,
        business_user_id: int,
        actor_id: int,
        payload: EmployeePermissionUpdate,
        ip_address=None,
        device_info=None,
    ) -> APIResponse:
        employee = repository.get_employee(
            db,
            business_id=business_id,
            business_user_id=business_user_id,
        )
        if employee is None:
            raise HTTPException(status_code=404, detail="Employee not found.")

        try:
            overrides = normalize_overrides(payload.permission_overrides)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        employee.permission_profile = payload.permission_profile
        employee.permission_overrides = overrides

        write_activity(
            db,
            business_id=business_id,
            business_user_id=actor_id,
            module_type="HR",
            action_type="EMPLOYEE_PERMISSIONS_UPDATE",
            description="Employee permission profile updated.",
            entity_id=employee.business_user_id,
            new_value={
                "permission_profile": employee.permission_profile,
                "permission_overrides": overrides,
            },
            ip_address=ip_address,
            device_info=device_info,
        )
        db.commit()
        db.refresh(employee)
        return APIResponse(
            success=True,
            message="Employee permissions updated successfully.",
            data=self._employee_read(db, employee),
            error=None,
        )

    def resign(
        self,
        db: Session,
        *,
        business_id: int,
        business_user_id: int,
        actor_id: int,
        payload: EmployeeResignRequest,
        ip_address=None,
        device_info=None,
    ) -> APIResponse:
        employee = repository.get_employee(
            db,
            business_id=business_id,
            business_user_id=business_user_id,
        )
        if employee is None:
            raise HTTPException(status_code=404, detail="Employee not found.")
        employee.status = "RESIGNED"
        employee.resigned_date = payload.resigned_date
        write_activity(
            db,
            business_id=business_id,
            business_user_id=actor_id,
            module_type="HR",
            action_type="EMPLOYEE_RESIGN",
            description="Employee marked as resigned.",
            entity_id=employee.business_user_id,
            new_value={
                "resigned_date": payload.resigned_date.isoformat(),
                "reason": payload.reason,
            },
            ip_address=ip_address,
            device_info=device_info,
        )
        db.commit(); db.refresh(employee)
        return APIResponse(success=True, message="Employee resigned successfully.", data=self._employee_read(db, employee), error=None)

    def deactivate(
        self,
        db: Session,
        *,
        business_id: int,
        business_user_id: int,
        actor_id: int,
        payload: EmployeeStatusRequest,
        ip_address=None,
        device_info=None,
    ) -> APIResponse:
        employee = repository.get_employee(db, business_id=business_id, business_user_id=business_user_id)
        if employee is None:
            raise HTTPException(status_code=404, detail="Employee not found.")
        employee.status = "INACTIVE"
        write_activity(db,business_id=business_id,business_user_id=actor_id,module_type="HR",action_type="EMPLOYEE_DEACTIVATE",description="Employee access deactivated.",entity_id=employee.business_user_id,new_value={"reason":payload.reason},ip_address=ip_address,device_info=device_info)
        db.commit(); db.refresh(employee)
        return APIResponse(success=True,message="Employee deactivated successfully.",data=self._employee_read(db,employee),error=None)

    def reactivate(
        self,
        db: Session,
        *,
        business_id: int,
        business_user_id: int,
        actor_id: int,
        payload: EmployeeStatusRequest,
        ip_address=None,
        device_info=None,
    ) -> APIResponse:
        employee = repository.get_employee(db, business_id=business_id, business_user_id=business_user_id)
        if employee is None:
            raise HTTPException(status_code=404, detail="Employee not found.")
        employee.status = "ACTIVE"
        employee.resigned_date = None
        write_activity(db,business_id=business_id,business_user_id=actor_id,module_type="HR",action_type="EMPLOYEE_REACTIVATE",description="Employee access reactivated.",entity_id=employee.business_user_id,new_value={"reason":payload.reason},ip_address=ip_address,device_info=device_info)
        db.commit(); db.refresh(employee)
        return APIResponse(success=True,message="Employee reactivated successfully.",data=self._employee_read(db,employee),error=None)


service = EmployeeService()
