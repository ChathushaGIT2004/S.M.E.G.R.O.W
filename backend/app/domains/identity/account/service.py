from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.core.media_storage import remove_media_url
from app.models.business import Business
from app.models.business_user import BusinessUser
from app.models.notification import Notification
from app.models.payroll import Payroll
from app.models.request_log import EmployeeRequest
from app.models.user import User
from app.domains.hr.requests.record_schema import EmployeeRequestCreate
from app.domains.hr.requests.record_service import service as request_service
from app.domains.hr.permissions import resolve_member_permissions
from app.domains.identity.account.schema import (
    MyAccessRead,
    MyAccountSummaryRead,
    MyMessageRead,
    MyOnboardingRead,
    MyPaymentsRead,
    MyPayrollRead,
    MyProfileRead,
    MyProfileUpdate,
    MyRequestRead,
)


ZERO = Decimal("0")


class MyAccountService:
    def _context(self, db: Session, *, business_id: int, business_user_id: int, user_id: int):
        membership = db.scalar(
            select(BusinessUser).where(
                BusinessUser.business_id == business_id,
                BusinessUser.business_user_id == business_user_id,
                BusinessUser.user_id == user_id,
            )
        )
        if membership is None or str(membership.status).upper() != "ACTIVE":
            raise HTTPException(status_code=403, detail="Active business membership required.")
        user = db.get(User, user_id)
        business = db.get(Business, business_id)
        if user is None:
            raise HTTPException(status_code=404, detail="User account not found.")
        if business is None:
            raise HTTPException(status_code=404, detail="Business not found.")
        return user, membership, business

    @staticmethod
    def _profile(user: User) -> MyProfileRead:
        return MyProfileRead(
            user_id=user.user_id,
            name=user.name,
            email=user.email,
            phone=user.phone,
            address=getattr(user, "address", None),
            nic=user.nic,
            dob=user.dob,
            bank_acc_no=user.bank_acc_no,
            profile_image_url=getattr(user, "profile_image_url", None),
        )

    @staticmethod
    def _access(membership: BusinessUser, business: Business) -> MyAccessRead:
        role = str(membership.role or "").upper()
        permissions = ["FULL BUSINESS ACCESS"] if role == "OWNER" else sorted(
            resolve_member_permissions(
                role,
                membership.permission_profile,
                membership.permission_overrides,
            )
        )
        role_data = dict(membership.role_data or {})
        return MyAccessRead(
            business_id=business.business_id,
            business_name=business.name,
            business_logo_url=business.logo_url,
            business_user_id=membership.business_user_id,
            role=role,
            is_primary_owner=bool(membership.is_primary_owner),
            status=membership.status,
            permission_profile=membership.permission_profile,
            effective_permissions=permissions,
            employment=dict(role_data.get("employment") or {}),
        )

    def _payments(self, db: Session, *, business_id: int, business_user_id: int) -> MyPaymentsRead:
        rows = list(
            db.scalars(
                select(Payroll)
                .where(
                    Payroll.business_id == business_id,
                    Payroll.business_user_id == business_user_id,
                )
                .order_by(Payroll.payperiod_end_date.desc(), Payroll.payroll_id.desc())
                .limit(36)
            ).all()
        )
        today = date.today()
        this_month = ZERO
        paid = ZERO
        upcoming = ZERO
        pending = ZERO
        next_date = None
        items: list[MyPayrollRead] = []
        for row in rows:
            amount = Decimal(str(row.total_pay or 0))
            status = str(row.status or "").upper()
            if row.payperiod_end_date and row.payperiod_end_date.year == today.year and row.payperiod_end_date.month == today.month:
                this_month += amount
            if status == "PAID":
                paid += amount
            elif status == "APPROVED":
                upcoming += amount
                if next_date is None or row.payperiod_end_date < next_date:
                    next_date = row.payperiod_end_date
            elif status == "DRAFT":
                pending += amount
            items.append(MyPayrollRead(
                payroll_id=row.payroll_id,
                payperiod_start_date=row.payperiod_start_date,
                payperiod_end_date=row.payperiod_end_date,
                basic_pay=row.basic_pay,
                overtime_pay=row.overtime_pay,
                attendance_pay=row.attendance_pay,
                bonus_pay=row.bonus_pay,
                commission_pay=row.commission_pay,
                deduction_pay=row.deduction_pay,
                total_pay=row.total_pay,
                status=row.status,
                generated_date=row.generated_date,
                payment_date=row.payment_date,
            ))
        return MyPaymentsRead(
            this_month_total=this_month,
            paid_total=paid,
            upcoming_total=upcoming,
            pending_total=pending,
            next_payment_date=next_date,
            items=items,
        )

    def summary(self, db: Session, *, business_id: int, business_user_id: int, user_id: int) -> APIResponse:
        user, membership, business = self._context(
            db, business_id=business_id, business_user_id=business_user_id, user_id=user_id
        )
        pending_requests = int(db.scalar(select(func.count()).select_from(EmployeeRequest).where(
            EmployeeRequest.business_id == business_id,
            EmployeeRequest.requested_by == business_user_id,
            func.upper(EmployeeRequest.status) == "PENDING",
        )) or 0)
        unread_messages = int(db.scalar(select(func.count()).select_from(Notification).where(
            Notification.business_id == business_id,
            Notification.business_user_id == business_user_id,
            Notification.status == "OPEN",
            Notification.is_read.is_(False),
        )) or 0)
        data = MyAccountSummaryRead(
            profile=self._profile(user),
            access=self._access(membership, business),
            payments=self._payments(db, business_id=business_id, business_user_id=business_user_id),
            pending_requests=pending_requests,
            unread_messages=unread_messages,
        )
        return APIResponse(success=True, message="My account summary retrieved.", data=data, error=None)

    def profile(self, db: Session, *, business_id: int, business_user_id: int, user_id: int) -> APIResponse:
        user, _, _ = self._context(db, business_id=business_id, business_user_id=business_user_id, user_id=user_id)
        return APIResponse(success=True, message="Profile retrieved.", data=self._profile(user), error=None)

    def update_profile(self, db: Session, *, business_id: int, business_user_id: int, user_id: int, payload: MyProfileUpdate) -> APIResponse:
        user, _, _ = self._context(db, business_id=business_id, business_user_id=business_user_id, user_id=user_id)
        values = payload.model_dump(exclude_unset=True)
        if "name" in values and not values["name"]:
            raise HTTPException(status_code=400, detail="Name cannot be blank.")
        for field, value in values.items():
            setattr(user, field, value)
        db.commit(); db.refresh(user)
        return APIResponse(success=True, message="Profile updated. Email remains managed by authentication.", data=self._profile(user), error=None)

    def set_profile_image(self, db: Session, *, business_id: int, business_user_id: int, user_id: int, image_url: str) -> APIResponse:
        user, _, _ = self._context(db, business_id=business_id, business_user_id=business_user_id, user_id=user_id)
        old = getattr(user, "profile_image_url", None)
        user.profile_image_url = image_url
        db.commit(); db.refresh(user)
        if old and old != image_url:
            remove_media_url(old)
        return APIResponse(success=True, message="Profile picture updated.", data=self._profile(user), error=None)

    def remove_profile_image(self, db: Session, *, business_id: int, business_user_id: int, user_id: int) -> APIResponse:
        user, _, _ = self._context(db, business_id=business_id, business_user_id=business_user_id, user_id=user_id)
        old = getattr(user, "profile_image_url", None)
        user.profile_image_url = None
        db.commit(); db.refresh(user)
        remove_media_url(old)
        return APIResponse(success=True, message="Profile picture removed.", data=self._profile(user), error=None)

    @staticmethod
    def _onboarding_steps(role: str, is_primary_owner: bool) -> list[str]:
        role = str(role or "").upper()
        if role == "OWNER":
            return [
                "Understand the SMEGROW workspace and business dashboard.",
                "Complete your business profile and opening capital setup.",
                "Add products, inventory, customers and suppliers.",
                "Create sales invoices and understand receivables.",
                "Review accounting drafts before posting them.",
                "Use reports and AI insights to monitor business performance.",
            ]
        if role == "PARTNER":
            return [
                "Understand your role and effective permissions.",
                "Review the dashboard and the modules shared with you.",
                "Learn sales, inventory, finance and reporting concepts relevant to your access.",
                "Use My Account for payments, requests and private messages.",
                "Use Learn SMEGROW whenever you need a business/accounting explanation.",
            ]
        return [
            "Understand your role and the modules you are allowed to use.",
            "Learn the daily workflow for sales, inventory, customers or other assigned areas.",
            "Use My Account to view payments, requests, access and messages.",
            "Learn the basic business terms used in SMEGROW.",
            "Use Learn SMEGROW whenever you need help.",
        ]

    def onboarding_status(self, db: Session, *, business_id: int, business_user_id: int, user_id: int) -> APIResponse:
        _, membership, _ = self._context(
            db, business_id=business_id, business_user_id=business_user_id, user_id=user_id
        )
        data = MyOnboardingRead(
            business_id=membership.business_id,
            business_user_id=membership.business_user_id,
            role=str(membership.role or "").upper(),
            is_primary_owner=bool(membership.is_primary_owner),
            completed=bool(getattr(membership, "onboarding_completed", False)),
            completed_at=getattr(membership, "onboarding_completed_at", None),
            version=str(getattr(membership, "onboarding_version", "1") or "1"),
            recommended_steps=self._onboarding_steps(membership.role, membership.is_primary_owner),
        )
        return APIResponse(success=True, message="Onboarding status retrieved.", data=data, error=None)

    def complete_onboarding(self, db: Session, *, business_id: int, business_user_id: int, user_id: int) -> APIResponse:
        _, membership, _ = self._context(
            db, business_id=business_id, business_user_id=business_user_id, user_id=user_id
        )
        membership.onboarding_completed = True
        membership.onboarding_completed_at = datetime.now(timezone.utc)
        membership.onboarding_version = "1"
        db.commit()
        db.refresh(membership)
        return self.onboarding_status(
            db,
            business_id=business_id,
            business_user_id=business_user_id,
            user_id=user_id,
        )

    def access(self, db: Session, *, business_id: int, business_user_id: int, user_id: int) -> APIResponse:
        _, membership, business = self._context(db, business_id=business_id, business_user_id=business_user_id, user_id=user_id)
        return APIResponse(success=True, message="Access details retrieved.", data=self._access(membership, business), error=None)

    def payments(self, db: Session, *, business_id: int, business_user_id: int, user_id: int) -> APIResponse:
        self._context(db, business_id=business_id, business_user_id=business_user_id, user_id=user_id)
        return APIResponse(success=True, message="Payment history retrieved.", data=self._payments(db, business_id=business_id, business_user_id=business_user_id), error=None)

    def requests(self, db: Session, *, business_id: int, business_user_id: int, user_id: int) -> APIResponse:
        self._context(db, business_id=business_id, business_user_id=business_user_id, user_id=user_id)
        rows = list(db.scalars(select(EmployeeRequest).where(
            EmployeeRequest.business_id == business_id,
            EmployeeRequest.requested_by == business_user_id,
        ).order_by(EmployeeRequest.request_id.desc()).limit(200)).all())
        items = [MyRequestRead(
            request_id=x.request_id,
            requested_date=x.requested_date,
            request_type=x.request_type,
            title=x.title,
            description=x.description,
            start_date=x.start_date,
            end_date=x.end_date,
            requested_amount=x.requested_amount,
            request_data=dict(x.request_data or {}),
            status=x.status,
            reviewed_date=x.reviewed_date,
            review_notes=x.review_notes,
            created_at=x.created_at,
        ) for x in rows]
        return APIResponse(success=True, message="My requests retrieved.", data=items, error=None)

    def create_request(self, db: Session, *, payload: EmployeeRequestCreate, business_id: int, business_user_id: int, user_id: int, ip_address=None, device_info=None) -> APIResponse:
        self._context(db, business_id=business_id, business_user_id=business_user_id, user_id=user_id)
        return request_service.create(
            db,
            payload=payload,
            business_id=business_id,
            business_user_id=business_user_id,
            ip_address=ip_address,
            device_info=device_info,
        )

    def messages(self, db: Session, *, business_id: int, business_user_id: int, user_id: int) -> APIResponse:
        self._context(db, business_id=business_id, business_user_id=business_user_id, user_id=user_id)
        rows = list(db.scalars(select(Notification).where(
            Notification.business_id == business_id,
            Notification.business_user_id == business_user_id,
            Notification.status == "OPEN",
        ).order_by(Notification.notification_id.desc()).limit(200)).all())
        items = [MyMessageRead(
            notification_id=x.notification_id,
            notification_type=x.notification_type,
            title=x.title,
            message=x.message,
            severity=x.severity,
            entity_type=x.entity_type,
            entity_id=x.entity_id,
            is_read=x.is_read,
            created_at=x.created_at,
            read_at=x.read_at,
        ) for x in rows]
        return APIResponse(success=True, message="Messages retrieved.", data=items, error=None)

    def mark_message_read(self, db: Session, *, notification_id: int, business_id: int, business_user_id: int, user_id: int) -> APIResponse:
        self._context(db, business_id=business_id, business_user_id=business_user_id, user_id=user_id)
        row = db.scalar(select(Notification).where(
            Notification.notification_id == notification_id,
            Notification.business_id == business_id,
            Notification.business_user_id == business_user_id,
        ))
        if row is None:
            raise HTTPException(status_code=404, detail="Message not found.")
        row.is_read = True
        row.read_at = datetime.now(timezone.utc)
        db.commit(); db.refresh(row)
        item = MyMessageRead(
            notification_id=row.notification_id,
            notification_type=row.notification_type,
            title=row.title,
            message=row.message,
            severity=row.severity,
            entity_type=row.entity_type,
            entity_id=row.entity_id,
            is_read=row.is_read,
            created_at=row.created_at,
            read_at=row.read_at,
        )
        return APIResponse(success=True, message="Message marked as read.", data=item, error=None)


service = MyAccountService()
