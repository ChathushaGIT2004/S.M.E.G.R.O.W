from __future__ import annotations

import hashlib
import secrets
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from urllib.parse import urlencode

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.core.config import settings
from app.models.auth_session import AuthSession
from app.models.business import Business
from app.models.business_invitation import BusinessInvitation
from app.models.business_user import BusinessUser
from app.models.user import User
from app.domains.identity.authentication.email_service import email_service
from app.domains.business.admin.repository import repository
from app.domains.business.admin.schema import (
    ActivityListRead,
    ActivityRead,
    AdminConfigRead,
    AdminSummaryRead,
    BusinessDeleteRead,
    BusinessDeleteRequest,
    InvitationCreate,
    InvitationListRead,
    InvitationRead,
    MemberListRead,
    MemberPermissionUpdate,
    MemberProfileUpdate,
    MemberRead,
    MemberStatusRequest,
    PublicInvitationAcceptRead,
    PublicInvitationRead,
    TransferOwnershipRequest,
)
from app.core.activity import write_activity
from app.domains.reporting.notifications.service import service as notification_service
from app.domains.hr.constants import BUSINESS_ROLES, EMPLOYMENT_TYPES
from app.domains.hr.permissions import (
    assignable_permission_catalog,
    normalize_overrides,
    permission_profile_catalog,
    resolve_member_permissions,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _token_hash(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _clean_url(value: str) -> str:
    return str(value or "").rstrip("/")


class BusinessAdminService:
    def _actor(self, db: Session, *, business_id: int, actor_id: int) -> BusinessUser:
        actor = repository.actor(db, business_id=business_id, business_user_id=actor_id)
        if actor is None or str(actor.status).upper() != "ACTIVE":
            raise HTTPException(status_code=403, detail="Active business membership required.")
        return actor

    def _require_owner(self, db: Session, *, business_id: int, actor_id: int) -> BusinessUser:
        actor = self._actor(db, business_id=business_id, actor_id=actor_id)
        if str(actor.role).upper() != "OWNER":
            raise HTTPException(status_code=403, detail="Business owner access is required.")
        return actor

    def _require_primary_owner(self, db: Session, *, business_id: int, actor_id: int) -> BusinessUser:
        actor = self._require_owner(db, business_id=business_id, actor_id=actor_id)
        if not bool(actor.is_primary_owner):
            raise HTTPException(status_code=403, detail="Primary owner access is required for this action.")
        return actor

    @staticmethod
    def _member_read(db: Session, member: BusinessUser) -> MemberRead:
        user = repository.user(db, member.user_id)
        if user is None:
            raise HTTPException(status_code=500, detail="Member user account is missing.")
        role = str(member.role).upper()
        effective = resolve_member_permissions(role, member.permission_profile, member.permission_overrides)
        return MemberRead(
            business_user_id=member.business_user_id,
            user_id=member.user_id,
            business_id=member.business_id,
            name=user.name,
            email=user.email,
            phone=getattr(user, "phone", None),
            nic=user.nic,
            dob=user.dob,
            bank_acc_no=user.bank_acc_no,
            profile_image_url=getattr(user, "profile_image_url", None),
            role=role,
            is_primary_owner=bool(member.is_primary_owner),
            status=str(member.status).upper(),
            employment_type=member.employment_type,
            permission_profile=member.permission_profile,
            permission_overrides=dict(member.permission_overrides or {}),
            effective_permissions=sorted(effective),
            role_data=dict(member.role_data or {}),
            joined_date=member.joined_date,
            resigned_date=member.resigned_date,
            invited_by=member.invited_by,
            invited_at=member.invited_at,
            accepted_at=member.accepted_at,
            created_at=member.created_at,
            updated_at=member.updated_at,
        )

    @staticmethod
    def _invitation_read(invitation: BusinessInvitation, *, url: str | None = None, email_sent: bool | None = None) -> InvitationRead:
        return InvitationRead(
            invitation_id=invitation.invitation_id,
            business_id=invitation.business_id,
            business_user_id=invitation.business_user_id,
            name=invitation.name,
            email=invitation.email,
            phone=invitation.phone,
            role=invitation.role,
            permission_profile=invitation.permission_profile,
            status=invitation.status,
            expires_at=invitation.expires_at,
            accepted_at=invitation.accepted_at,
            created_at=invitation.created_at,
            invitation_url=url,
            email_sent=email_sent,
        )

    @staticmethod
    def _default_pay_type(employment_type: str | None) -> str:
        value = str(employment_type or "FULL_TIME").upper()
        if value in {"DAILY_WAGE", "DAILY_WORKER", "TEMPORARY"}:
            return "DAILY"
        if value in {"PART_TIME", "HOURLY_WORKER"}:
            return "HOURLY"
        return "MONTHLY"

    def _employee_role_data(self, payload: InvitationCreate) -> dict:
        pay_type = str(payload.pay_type or self._default_pay_type(payload.employment_type)).upper()
        if pay_type not in {"MONTHLY", "DAILY", "HOURLY"}:
            raise HTTPException(status_code=400, detail="pay_type must be MONTHLY, DAILY or HOURLY.")
        salary = {
            "pay_type": pay_type,
            "basic_salary": str(payload.basic_salary or Decimal("0")) if pay_type == "MONTHLY" else None,
            "daily_rate": str(payload.daily_rate or Decimal("0")) if pay_type == "DAILY" else None,
            "hourly_rate": str(payload.hourly_rate or Decimal("0")) if pay_type == "HOURLY" else None,
            "currency": "LKR",
        }
        return {
            "employment": {
                "employee_code": None,
                "designation": payload.designation,
                "department": payload.department,
                "notes": payload.notes,
            },
            "salary": salary,
            "overtime": {
                "enabled": payload.overtime_rate is not None,
                "hourly_rate": str(payload.overtime_rate or Decimal("0")),
                "maximum_hours_per_month": None,
            },
            "allowances": {
                "transport": str(payload.transport_allowance),
                "meal": str(payload.meal_allowance),
                "attendance": str(payload.attendance_allowance),
                "other": [],
            },
            "working": {"hours_per_day": None, "days_per_week": None},
        }

    def _member_role_data(self, payload: InvitationCreate) -> dict:
        if payload.role == "EMPLOYEE":
            return self._employee_role_data(payload)
        if payload.role == "PARTNER":
            return {
                "partnership": {
                    "title": payload.designation or "Business Partner",
                    "department": payload.department,
                    "notes": payload.notes,
                }
            }
        return {"ownership": {"title": payload.designation or "Business Owner", "notes": payload.notes}}

    def _invite_url(self, raw_token: str) -> str:
        query = urlencode({"token": raw_token, "api": _clean_url(settings.PUBLIC_API_URL)})
        return f"{_clean_url(settings.PUBLIC_APP_URL)}/business-invitation.html?{query}"

    def config(self, db: Session, *, business_id: int, actor_id: int) -> APIResponse:
        self._actor(db, business_id=business_id, actor_id=actor_id)
        return APIResponse(
            success=True,
            message="Business administration configuration retrieved.",
            data=AdminConfigRead(
                roles=list(BUSINESS_ROLES),
                employment_types=list(EMPLOYMENT_TYPES),
                employee_permission_profiles=permission_profile_catalog("EMPLOYEE"),
                partner_permission_profiles=permission_profile_catalog("PARTNER"),
                assignable_employee_permissions=sorted(assignable_permission_catalog("EMPLOYEE")),
                assignable_partner_permissions=sorted(assignable_permission_catalog("PARTNER")),
            ),
            error=None,
        )

    def summary(self, db: Session, *, business_id: int, actor_id: int) -> APIResponse:
        self._actor(db, business_id=business_id, actor_id=actor_id)
        rows = repository.list_members(db, business_id=business_id)
        members = [m for m, _ in rows if str(m.status).upper() != "REMOVED"]
        invitations = repository.list_invitations(db, business_id=business_id)
        now = _utcnow()
        pending = 0
        for inv in invitations:
            if inv.status == "PENDING" and inv.expires_at > now:
                pending += 1
        data = AdminSummaryRead(
            team_members=len(members),
            owners=sum(str(x.role).upper() == "OWNER" for x in members),
            partners=sum(str(x.role).upper() == "PARTNER" for x in members),
            employees=sum(str(x.role).upper() == "EMPLOYEE" for x in members),
            active=sum(str(x.status).upper() == "ACTIVE" for x in members),
            suspended=sum(str(x.status).upper() == "SUSPENDED" for x in members),
            pending_invitations=pending,
        )
        return APIResponse(success=True, message="Business administration summary retrieved.", data=data, error=None)

    def list_members(self, db: Session, *, business_id: int, actor_id: int, search: str | None = None, role: str | None = None, status: str | None = None) -> APIResponse:
        self._actor(db, business_id=business_id, actor_id=actor_id)
        rows = repository.list_members(db, business_id=business_id, search=search, role=role, status=status)
        items = [self._member_read(db, member) for member, _ in rows]
        return APIResponse(success=True, message="Business members retrieved.", data=MemberListRead(items=items, total=len(items)), error=None)

    def get_member(self, db: Session, *, business_id: int, actor_id: int, business_user_id: int) -> APIResponse:
        self._actor(db, business_id=business_id, actor_id=actor_id)
        member = repository.member(db, business_id=business_id, business_user_id=business_user_id)
        if member is None:
            raise HTTPException(status_code=404, detail="Business member not found.")
        return APIResponse(success=True, message="Business member retrieved.", data=self._member_read(db, member), error=None)

    def create_invitation(self, db: Session, *, business_id: int, actor_id: int, payload: InvitationCreate, ip_address=None, device_info=None) -> APIResponse:
        actor = self._require_owner(db, business_id=business_id, actor_id=actor_id)
        if payload.role == "OWNER" and not actor.is_primary_owner:
            raise HTTPException(status_code=403, detail="Only the primary owner can invite another owner.")

        email = str(payload.email).strip().lower()
        user = repository.user_by_email(db, email)
        if user is None:
            user = User(name=payload.name, email=email, phone=payload.phone, status="ACTIVE")
            db.add(user)
            db.flush()
        else:
            if str(user.status).upper() != "ACTIVE":
                raise HTTPException(status_code=409, detail="Existing user account is inactive.")
            if payload.phone and not getattr(user, "phone", None):
                user.phone = payload.phone

        try:
            overrides = normalize_overrides(payload.permission_overrides, role=payload.role)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        now = _utcnow()
        role_data = self._member_role_data(payload)
        existing = repository.membership_for_user(db, business_id=business_id, user_id=user.user_id)
        membership = None

        if existing is not None:
            existing_status = str(existing.status or "").upper()

            if existing_status == "ACTIVE":
                raise HTTPException(
                    status_code=409,
                    detail="This person is already an active member of this business. Manage the existing member instead.",
                )
            if existing_status == "SUSPENDED":
                raise HTTPException(
                    status_code=409,
                    detail="This person already has a suspended membership. Reactivate or manage the existing member instead.",
                )

            if existing_status == "INVITED":
                pending_invitation = repository.pending_invitation_for_member(
                    db, business_id=business_id, business_user_id=existing.business_user_id
                )
                if pending_invitation is not None:
                    # A repeated Add Member action should renew the existing secure
                    # invitation rather than fail with a duplicate-membership 409.
                    existing.role = payload.role
                    existing.is_primary_owner = False
                    existing.invited_by = actor_id
                    existing.invited_at = now
                    existing.accepted_at = None
                    existing.employment_type = payload.employment_type if payload.role == "EMPLOYEE" else None
                    existing.permission_profile = payload.permission_profile if payload.role in {"PARTNER", "EMPLOYEE"} else None
                    existing.role_data = role_data
                    existing.permission_overrides = overrides
                    existing.joined_date = payload.joined_date
                    existing.resigned_date = None
                    existing.status = "INVITED"

                    if payload.role == "EMPLOYEE":
                        updated_role_data = deepcopy(existing.role_data or {})
                        employment = dict(updated_role_data.get("employment") or {})
                        employment["employee_code"] = employment.get("employee_code") or f"EMP-{business_id:04d}-{existing.business_user_id:05d}"
                        updated_role_data["employment"] = employment
                        existing.role_data = updated_role_data

                    raw_token = secrets.token_urlsafe(32)
                    pending_invitation.name = payload.name
                    pending_invitation.email = email
                    pending_invitation.phone = payload.phone
                    pending_invitation.role = payload.role
                    pending_invitation.permission_profile = payload.permission_profile
                    pending_invitation.permission_overrides = overrides
                    pending_invitation.member_data = {
                        "employment_type": payload.employment_type,
                        "joined_date": payload.joined_date.isoformat(),
                        "role_data": existing.role_data,
                    }
                    pending_invitation.token_hash = _token_hash(raw_token)
                    pending_invitation.status = "PENDING"
                    pending_invitation.expires_at = now + timedelta(days=payload.expires_in_days)
                    pending_invitation.accepted_at = None
                    pending_invitation.cancelled_at = None

                    write_activity(
                        db,
                        business_id=business_id,
                        business_user_id=actor_id,
                        module_type="BUSINESS_ADMIN",
                        action_type="INVITATION_RENEW",
                        description=f"Pending invitation renewed for {email}.",
                        entity_id=existing.business_user_id,
                        new_value={"email": email, "role": payload.role, "permission_profile": payload.permission_profile},
                        ip_address=ip_address,
                        device_info=device_info,
                    )
                    db.commit()
                    db.refresh(pending_invitation)

                    business = db.get(Business, business_id)
                    url = self._invite_url(raw_token)
                    email_sent = False
                    try:
                        email_service.send_business_member_invitation(
                            to_email=email,
                            invitee_name=payload.name,
                            business_name=business.name if business else "SMEGROW Business",
                            role=payload.role,
                            invitation_url=url,
                            expires_in_days=payload.expires_in_days,
                        )
                        email_sent = True
                    except Exception:
                        email_sent = False

                    message = (
                        "Existing pending invitation renewed and email sent."
                        if email_sent
                        else "Existing pending invitation renewed. Email delivery failed, but the new secure link is available to copy."
                    )
                    return APIResponse(
                        success=True,
                        message=message,
                        data=self._invitation_read(pending_invitation, url=url, email_sent=email_sent),
                        error=None,
                    )

            if existing_status not in {"INVITED", "REMOVED", "RESIGNED", "TERMINATED"}:
                raise HTTPException(
                    status_code=409,
                    detail=f"This person already has a {existing_status.lower() or 'existing'} membership. Manage that membership instead.",
                )

            # Re-invite a previously cancelled/removed member by reusing the
            # historical membership row. This preserves old sales/payroll/audit
            # references while giving the member a fresh invitation lifecycle.
            membership = existing
            membership.role = payload.role
            membership.is_primary_owner = False
            membership.invited_by = actor_id
            membership.invited_at = now
            membership.accepted_at = None
            membership.employment_type = payload.employment_type if payload.role == "EMPLOYEE" else None
            membership.permission_profile = payload.permission_profile if payload.role in {"PARTNER", "EMPLOYEE"} else None
            membership.role_data = role_data
            membership.permission_overrides = overrides
            membership.joined_date = payload.joined_date
            membership.resigned_date = None
            membership.status = "INVITED"
        else:
            if repository.pending_for_email(db, business_id=business_id, email=email) is not None:
                raise HTTPException(
                    status_code=409,
                    detail="A pending invitation already exists for this email. Open Invitations and resend it.",
                )

            membership = BusinessUser(
                user_id=user.user_id,
                business_id=business_id,
                role=payload.role,
                is_primary_owner=False,
                invited_by=actor_id,
                invited_at=now,
                accepted_at=None,
                employment_type=payload.employment_type if payload.role == "EMPLOYEE" else None,
                permission_profile=payload.permission_profile if payload.role in {"PARTNER", "EMPLOYEE"} else None,
                role_data=role_data,
                permission_overrides=overrides,
                joined_date=payload.joined_date,
                resigned_date=None,
                status="INVITED",
            )
            db.add(membership)
            db.flush()

        if payload.role == "EMPLOYEE":
            role_data = deepcopy(membership.role_data or {})
            employment = dict(role_data.get("employment") or {})
            employment["employee_code"] = employment.get("employee_code") or f"EMP-{business_id:04d}-{membership.business_user_id:05d}"
            role_data["employment"] = employment
            membership.role_data = role_data

        raw_token = secrets.token_urlsafe(32)
        invitation = BusinessInvitation(
            business_id=business_id,
            user_id=user.user_id,
            business_user_id=membership.business_user_id,
            invited_by=actor_id,
            name=payload.name,
            email=email,
            phone=payload.phone,
            role=payload.role,
            permission_profile=payload.permission_profile,
            permission_overrides=overrides,
            member_data={
                "employment_type": payload.employment_type,
                "joined_date": payload.joined_date.isoformat(),
                "role_data": membership.role_data,
            },
            token_hash=_token_hash(raw_token),
            status="PENDING",
            expires_at=now + timedelta(days=payload.expires_in_days),
        )
        db.add(invitation)
        db.flush()

        write_activity(
            db,
            business_id=business_id,
            business_user_id=actor_id,
            module_type="BUSINESS_ADMIN",
            action_type="MEMBER_INVITE",
            description=f"{payload.role.title()} invitation created for {email}.",
            entity_id=membership.business_user_id,
            new_value={"email": email, "role": payload.role, "permission_profile": payload.permission_profile},
            ip_address=ip_address,
            device_info=device_info,
        )
        db.commit()
        db.refresh(invitation)

        business = db.get(Business, business_id)
        url = self._invite_url(raw_token)
        email_sent = False
        try:
            email_service.send_business_member_invitation(
                to_email=email,
                invitee_name=payload.name,
                business_name=business.name if business else "SMEGROW Business",
                role=payload.role,
                invitation_url=url,
                expires_in_days=payload.expires_in_days,
            )
            email_sent = True
        except Exception:
            email_sent = False

        message = "Invitation created and email sent." if email_sent else "Invitation created. Email delivery failed, but the secure link is available to copy."
        return APIResponse(success=True, message=message, data=self._invitation_read(invitation, url=url, email_sent=email_sent), error=None)

    def list_invitations(self, db: Session, *, business_id: int, actor_id: int) -> APIResponse:
        self._require_owner(db, business_id=business_id, actor_id=actor_id)
        items = repository.list_invitations(db, business_id=business_id)
        now = _utcnow()
        changed = False
        for item in items:
            if item.status == "PENDING" and item.expires_at <= now:
                item.status = "EXPIRED"
                changed = True
        if changed:
            db.commit()
        data = InvitationListRead(items=[self._invitation_read(x) for x in items], total=len(items))
        return APIResponse(success=True, message="Business invitations retrieved.", data=data, error=None)

    def resend_invitation(self, db: Session, *, business_id: int, actor_id: int, invitation_id: int, ip_address=None, device_info=None) -> APIResponse:
        self._require_owner(db, business_id=business_id, actor_id=actor_id)
        invitation = repository.invitation(db, business_id=business_id, invitation_id=invitation_id)
        if invitation is None:
            raise HTTPException(status_code=404, detail="Invitation not found.")
        if invitation.status in {"ACCEPTED", "CANCELLED"}:
            raise HTTPException(status_code=400, detail=f"Cannot resend a {invitation.status.lower()} invitation.")
        if str(invitation.role).upper() == "OWNER":
            self._require_primary_owner(db, business_id=business_id, actor_id=actor_id)
        raw_token = secrets.token_urlsafe(32)
        invitation.token_hash = _token_hash(raw_token)
        invitation.status = "PENDING"
        invitation.expires_at = _utcnow() + timedelta(days=7)
        invitation.cancelled_at = None
        write_activity(db,business_id=business_id,business_user_id=actor_id,module_type="BUSINESS_ADMIN",action_type="INVITATION_RESEND",description=f"Invitation resent to {invitation.email}.",entity_id=invitation.business_user_id,ip_address=ip_address,device_info=device_info)
        db.commit(); db.refresh(invitation)
        business = db.get(Business, business_id)
        url = self._invite_url(raw_token)
        sent = False
        try:
            email_service.send_business_member_invitation(to_email=invitation.email,invitee_name=invitation.name,business_name=business.name if business else "SMEGROW Business",role=invitation.role,invitation_url=url,expires_in_days=7)
            sent = True
        except Exception:
            pass
        return APIResponse(success=True,message="Invitation renewed." if sent else "Invitation renewed; email delivery failed.",data=self._invitation_read(invitation,url=url,email_sent=sent),error=None)

    def cancel_invitation(self, db: Session, *, business_id: int, actor_id: int, invitation_id: int, ip_address=None, device_info=None) -> APIResponse:
        self._require_owner(db, business_id=business_id, actor_id=actor_id)
        invitation = repository.invitation(db, business_id=business_id, invitation_id=invitation_id)
        if invitation is None:
            raise HTTPException(status_code=404, detail="Invitation not found.")
        if invitation.status == "ACCEPTED":
            raise HTTPException(status_code=400, detail="Accepted invitations cannot be cancelled. Manage the member instead.")
        if str(invitation.role).upper() == "OWNER":
            self._require_primary_owner(db, business_id=business_id, actor_id=actor_id)
        invitation.status = "CANCELLED"
        invitation.cancelled_at = _utcnow()
        if invitation.business_user_id:
            member = repository.member(db,business_id=business_id,business_user_id=invitation.business_user_id)
            if member and member.status == "INVITED":
                member.status = "REMOVED"
        write_activity(db,business_id=business_id,business_user_id=actor_id,module_type="BUSINESS_ADMIN",action_type="INVITATION_CANCEL",description=f"Invitation cancelled for {invitation.email}.",entity_id=invitation.business_user_id,ip_address=ip_address,device_info=device_info)
        db.commit(); db.refresh(invitation)
        return APIResponse(success=True,message="Invitation cancelled.",data=self._invitation_read(invitation),error=None)

    def delete_business(self, db: Session, *, business_id: int, actor_id: int, payload: BusinessDeleteRequest, ip_address=None, device_info=None) -> APIResponse:
        actor = self._require_primary_owner(db, business_id=business_id, actor_id=actor_id)
        business = db.get(Business, business_id)
        if business is None:
            raise HTTPException(status_code=404, detail="Business not found.")
        if str(payload.confirmation_name or "").strip().lower() != str(business.name or "").strip().lower():
            raise HTTPException(status_code=400, detail="Business name confirmation does not match.")

        member_rows = repository.list_members(db, business_id=business_id)
        member_ids = []
        for member, _user in member_rows:
            member_ids.append(member.business_user_id)
            member.status = "REMOVED"
            member.resigned_date = datetime.now().date()

        for invitation in repository.list_invitations(db, business_id=business_id):
            if invitation.status == "PENDING":
                invitation.status = "CANCELLED"
                invitation.cancelled_at = _utcnow()

        if member_ids:
            sessions = list(db.scalars(select(AuthSession).where(AuthSession.selected_business_user_id.in_(member_ids), AuthSession.is_active.is_(True))).all())
            for session in sessions:
                session.is_active = False
                session.revoked_reason = "BUSINESS_DELETED"
                session.logged_out_at = _utcnow()

        business.status = "DELETED"
        business.updated_by = actor.business_user_id
        write_activity(
            db, business_id=business_id, business_user_id=actor_id, module_type="BUSINESS_ADMIN",
            action_type="BUSINESS_DELETE", description="Business soft-deleted and all memberships disabled.",
            entity_id=business_id, new_value={"status": "DELETED", "reason": payload.reason},
            ip_address=ip_address, device_info=device_info,
        )
        result = BusinessDeleteRead(
            business_id=business.business_id, business_name=business.name, status="DELETED", memberships_disabled=len(member_ids)
        )
        db.commit()
        return APIResponse(success=True, message="Business deleted from active use. Historical records were preserved.", data=result, error=None)

    def update_member(self, db: Session, *, business_id: int, actor_id: int, business_user_id: int, payload: MemberProfileUpdate, ip_address=None, device_info=None) -> APIResponse:
        actor = self._require_owner(db,business_id=business_id,actor_id=actor_id)
        member = repository.member(db,business_id=business_id,business_user_id=business_user_id)
        if member is None:
            raise HTTPException(status_code=404,detail="Business member not found.")
        if member.role == "OWNER" and not actor.is_primary_owner and member.business_user_id != actor.business_user_id:
            raise HTTPException(status_code=403,detail="Only the primary owner can edit another owner.")
        data = payload.model_dump(exclude_unset=True)
        if "joined_date" in data: member.joined_date = data.pop("joined_date")
        if member.role == "EMPLOYEE" and "employment_type" in data:
            member.employment_type = data.pop("employment_type")
        role_data = deepcopy(member.role_data or {})
        if member.role == "EMPLOYEE":
            employment = dict(role_data.get("employment") or {})
            for key in ("designation","department","notes"):
                if key in data: employment[key] = data.pop(key)
            role_data["employment"] = employment
            for section in ("salary","overtime","allowances","working"):
                if section in data and data[section] is not None:
                    role_data[section] = data.pop(section)
        else:
            section_name = "partnership" if member.role == "PARTNER" else "ownership"
            section = dict(role_data.get(section_name) or {})
            if "designation" in data: section["title"] = data.pop("designation")
            if "department" in data: section["department"] = data.pop("department")
            if "notes" in data: section["notes"] = data.pop("notes")
            role_data[section_name] = section
        member.role_data = role_data
        write_activity(db,business_id=business_id,business_user_id=actor_id,module_type="BUSINESS_ADMIN",action_type="MEMBER_UPDATE",description="Business member profile updated.",entity_id=member.business_user_id,new_value=payload.model_dump(exclude_unset=True,mode="json"),ip_address=ip_address,device_info=device_info)
        db.commit(); db.refresh(member)
        return APIResponse(success=True,message="Member profile updated.",data=self._member_read(db,member),error=None)

    def update_permissions(self, db: Session, *, business_id: int, actor_id: int, business_user_id: int, payload: MemberPermissionUpdate, ip_address=None, device_info=None) -> APIResponse:
        self._require_owner(db,business_id=business_id,actor_id=actor_id)
        member = repository.member(db,business_id=business_id,business_user_id=business_user_id)
        if member is None: raise HTTPException(status_code=404,detail="Business member not found.")
        role = str(member.role).upper()
        if role == "OWNER": raise HTTPException(status_code=400,detail="Owner access is role-based and cannot be reduced with a permission profile.")
        profile = payload.permission_profile.upper().strip()
        catalog = permission_profile_catalog(role)
        if profile not in catalog: raise HTTPException(status_code=400,detail=f"Invalid {role.lower()} permission profile.")
        try: overrides = normalize_overrides(payload.permission_overrides, role=role)
        except ValueError as exc: raise HTTPException(status_code=400,detail=str(exc)) from exc
        member.permission_profile = profile
        member.permission_overrides = overrides
        notification_service.send_to_member(
            db, business_id=business_id, business_user_id=member.business_user_id,
            notification_type="ACCESS_UPDATED", title="Business Access Updated",
            message=f"Your SMEGROW access profile was updated to {profile.replace('_',' ').title()}.",
            entity_type="MEMBER_ACCESS", entity_id=member.business_user_id, severity="INFO",
        )
        write_activity(db,business_id=business_id,business_user_id=actor_id,module_type="BUSINESS_ADMIN",action_type="MEMBER_PERMISSIONS_UPDATE",description=f"{role.title()} permissions updated.",entity_id=member.business_user_id,new_value={"permission_profile":profile,"permission_overrides":overrides},ip_address=ip_address,device_info=device_info)
        db.commit(); db.refresh(member)
        return APIResponse(success=True,message="Member permissions updated.",data=self._member_read(db,member),error=None)

    def _status_change(self, db: Session, *, business_id: int, actor_id: int, business_user_id: int, status: str, payload: MemberStatusRequest, ip_address=None, device_info=None) -> APIResponse:
        actor = self._require_owner(db,business_id=business_id,actor_id=actor_id)
        member = repository.member(db,business_id=business_id,business_user_id=business_user_id)
        if member is None: raise HTTPException(status_code=404,detail="Business member not found.")
        if member.is_primary_owner: raise HTTPException(status_code=400,detail="Transfer primary ownership before suspending or removing the primary owner.")
        if member.role == "OWNER" and not actor.is_primary_owner: raise HTTPException(status_code=403,detail="Only the primary owner can manage another owner.")
        if member.business_user_id == actor.business_user_id and status != "ACTIVE": raise HTTPException(status_code=400,detail="You cannot disable your own active owner membership from this action.")
        old = member.status
        member.status = status
        if status in {"REMOVED","RESIGNED","TERMINATED"}:
            member.resigned_date = datetime.now().date()
            pending_invite = repository.pending_invitation_for_member(
                db, business_id=business_id, business_user_id=member.business_user_id
            )
            if pending_invite is not None:
                pending_invite.status = "CANCELLED"
                pending_invite.cancelled_at = _utcnow()
        elif status == "ACTIVE":
            member.resigned_date = None
        write_activity(db,business_id=business_id,business_user_id=actor_id,module_type="BUSINESS_ADMIN",action_type=f"MEMBER_{status}",description=f"Member status changed from {old} to {status}.",entity_id=member.business_user_id,old_value={"status":old},new_value={"status":status,"reason":payload.reason},ip_address=ip_address,device_info=device_info)
        db.commit(); db.refresh(member)
        return APIResponse(success=True,message=f"Member status changed to {status}.",data=self._member_read(db,member),error=None)

    def suspend(self, db: Session, **kwargs) -> APIResponse:
        return self._status_change(db,status="SUSPENDED",**kwargs)

    def reactivate(self, db: Session, **kwargs) -> APIResponse:
        return self._status_change(db,status="ACTIVE",**kwargs)

    def remove(self, db: Session, **kwargs) -> APIResponse:
        return self._status_change(db,status="REMOVED",**kwargs)

    def transfer_ownership(self, db: Session, *, business_id: int, actor_id: int, payload: TransferOwnershipRequest, ip_address=None, device_info=None) -> APIResponse:
        actor = self._require_primary_owner(db,business_id=business_id,actor_id=actor_id)
        target = repository.member(db,business_id=business_id,business_user_id=payload.target_business_user_id)
        if target is None: raise HTTPException(status_code=404,detail="Target owner not found.")
        if str(target.role).upper() != "OWNER" or str(target.status).upper() != "ACTIVE":
            raise HTTPException(status_code=400,detail="Primary ownership can only be transferred to another active OWNER.")
        if target.business_user_id == actor.business_user_id:
            raise HTTPException(status_code=400,detail="This member is already the primary owner.")
        actor.is_primary_owner = False
        target.is_primary_owner = True
        write_activity(db,business_id=business_id,business_user_id=actor_id,module_type="BUSINESS_ADMIN",action_type="PRIMARY_OWNERSHIP_TRANSFER",description="Primary business ownership transferred.",entity_id=target.business_user_id,old_value={"primary_owner":actor.business_user_id},new_value={"primary_owner":target.business_user_id},ip_address=ip_address,device_info=device_info)
        db.commit(); db.refresh(target)
        return APIResponse(success=True,message="Primary ownership transferred successfully.",data=self._member_read(db,target),error=None)

    def activity(self, db: Session, *, business_id: int, actor_id: int, limit: int = 100) -> APIResponse:
        self._actor(db,business_id=business_id,actor_id=actor_id)
        rows = repository.admin_activity(db,business_id=business_id,limit=limit)
        items = [ActivityRead(log_id=log.log_id,actor_business_user_id=log.business_user_id,actor_name=actor_name,action_type=log.action_type,description=log.action_description,entity_id=log.entity_id,new_value=log.new_value,created_at=log.created_at) for log, actor_name in rows]
        return APIResponse(success=True,message="Business administration activity retrieved.",data=ActivityListRead(items=items,total=len(items)),error=None)

    # ------------------------------ Public invitation ------------------------------
    def _public_invitation(self, db: Session, raw_token: str) -> BusinessInvitation:
        invitation = repository.invitation_by_hash(db,_token_hash(raw_token))
        if invitation is None:
            raise HTTPException(status_code=404,detail="Invitation link is invalid.")
        now = _utcnow()
        if invitation.status == "PENDING" and invitation.expires_at <= now:
            invitation.status = "EXPIRED"; db.commit()
        if invitation.status in {"CANCELLED","EXPIRED"}:
            raise HTTPException(status_code=410,detail=f"This invitation is {invitation.status.lower()}.")
        return invitation

    def public_preview(self, db: Session, *, raw_token: str) -> APIResponse:
        invitation = self._public_invitation(db,raw_token)
        business = db.get(Business,invitation.business_id)
        if business is None: raise HTTPException(status_code=404,detail="Business no longer exists.")
        return APIResponse(success=True,message="Invitation retrieved.",data=PublicInvitationRead(business_name=business.name,business_logo_url=business.logo_url,invitee_name=invitation.name,email=invitation.email,role=invitation.role,expires_at=invitation.expires_at,status=invitation.status,already_accepted=invitation.status=="ACCEPTED"),error=None)

    def public_accept(self, db: Session, *, raw_token: str) -> APIResponse:
        invitation = self._public_invitation(db,raw_token)
        business = db.get(Business,invitation.business_id)
        if business is None: raise HTTPException(status_code=404,detail="Business no longer exists.")
        if invitation.status == "ACCEPTED":
            return APIResponse(success=True,message="Invitation was already accepted.",data=PublicInvitationAcceptRead(business_name=business.name,invitee_name=invitation.name,email=invitation.email,role=invitation.role,login_url=f"{_clean_url(settings.PUBLIC_APP_URL)}/login.html"),error=None)
        if not invitation.business_user_id:
            raise HTTPException(status_code=409,detail="Invitation membership is missing.")
        member = repository.member(db,business_id=invitation.business_id,business_user_id=invitation.business_user_id)
        if member is None: raise HTTPException(status_code=409,detail="Invitation membership no longer exists.")
        if str(member.status).upper() != "INVITED":
            raise HTTPException(status_code=409, detail="This membership is no longer awaiting invitation acceptance.")
        now = _utcnow()
        member.status = "ACTIVE"
        member.accepted_at = now
        invitation.status = "ACCEPTED"
        invitation.accepted_at = now
        write_activity(db,business_id=invitation.business_id,business_user_id=member.business_user_id,module_type="BUSINESS_ADMIN",action_type="MEMBER_INVITATION_ACCEPT",description=f"{invitation.role.title()} invitation accepted by {invitation.email}.",entity_id=member.business_user_id,new_value={"role":invitation.role,"email":invitation.email})
        db.commit()
        return APIResponse(success=True,message="Invitation accepted. You can now sign in to SMEGROW.",data=PublicInvitationAcceptRead(business_name=business.name,invitee_name=invitation.name,email=invitation.email,role=invitation.role,login_url=f"{_clean_url(settings.PUBLIC_APP_URL)}/login.html"),error=None)


service = BusinessAdminService()
