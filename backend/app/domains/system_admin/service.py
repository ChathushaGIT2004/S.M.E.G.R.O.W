from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from fastapi import HTTPException, Request
from sqlalchemy import String, and_, case, desc, func, or_, select
from sqlalchemy.orm import Session

from app.models.activity_log import ActivityLog
from app.models.ai_model_run import AIModelRun
from app.models.auth_credential import AuthCredential
from app.models.auth_session import AuthSession
from app.models.business import Business
from app.models.business_user import BusinessUser
from app.models.financial_transaction import FinancialTransaction
from app.models.subscription import Subscription
from app.models.subscription_plan import SubscriptionPlan
from app.models.tax import Tax, TaxRateVersion, TaxUpdateCandidate
from app.models.user import User
from app.integrations.ml_client import MLClient
from app.security.session_security import session_security
from app.core.platform_catalog import delete_tag, load_catalog, normalize_key, tags as catalog_tags, upsert_tag
from .audit import write_admin_audit
from .schema import (
    AccountActionRequest,
    BusinessStatusUpdate,
    CandidateReview,
    PlanCreate,
    PlanUpdate,
    TaxCreate,
    TaxRateCreate,
    CatalogTagCreate,
    CatalogTagUpdate,
)
from .security import mask_email, require_system_admin


def _json(v):
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, (date, datetime)):
        return v.isoformat()
    return v


def _admin(request: Request, db: Session):
    return require_system_admin(request, db)


def _ip(request: Request):
    return request.client.host if request.client else None


class SystemAdminService:
    def dashboard(self, db: Session):
        total_businesses = db.scalar(select(func.count(Business.business_id))) or 0
        active_businesses = db.scalar(select(func.count(Business.business_id)).where(func.upper(Business.status) == "ACTIVE")) or 0
        total_accounts = db.scalar(select(func.count(User.user_id)).where(func.upper(User.account_type) != "SYSTEM_ADMIN")) or 0
        active_accounts = db.scalar(select(func.count(User.user_id)).where(func.upper(User.account_type) != "SYSTEM_ADMIN", func.upper(User.status) == "ACTIVE")) or 0
        active_subscriptions = db.scalar(select(func.count(Subscription.subscription_id)).where(func.upper(Subscription.status) == "ACTIVE")) or 0
        active_sessions = db.scalar(select(func.count(AuthSession.session_id)).where(AuthSession.is_active.is_(True), AuthSession.session_type != "SYSTEM_ADMIN")) or 0
        failed_logins_24h = db.scalar(select(func.count(ActivityLog.log_id)).where(ActivityLog.action_type == "LOGIN_PASSWORD_FAILED", ActivityLog.created_at >= datetime.now(timezone.utc) - timedelta(hours=24))) or 0
        failed_payments = db.scalar(select(func.count(FinancialTransaction.transaction_id)).where(FinancialTransaction.transaction_type == "SUBSCRIPTION_PAYMENT", func.upper(FinancialTransaction.status) == "FAILED")) or 0

        dist = db.execute(
            select(SubscriptionPlan.plan_name, func.count(Subscription.subscription_id))
            .join(Subscription, Subscription.plan_id == SubscriptionPlan.plan_id)
            .where(func.upper(Subscription.status) == "ACTIVE")
            .group_by(SubscriptionPlan.plan_name)
            .order_by(SubscriptionPlan.plan_name)
        ).all()

        recent = db.execute(
            select(ActivityLog)
            .where(or_(ActivityLog.action_type.like("SYSTEM_ADMIN_%"), ActivityLog.action_type.like("SUBSCRIPTION_%"), ActivityLog.action_type.like("LOGIN_%"), ActivityLog.action_type.like("BUSINESS_%")))
            .order_by(ActivityLog.created_at.desc())
            .limit(12)
        ).scalars().all()

        return {
            "metrics": {
                "businesses": {"total": total_businesses, "active": active_businesses},
                "accounts": {"total": total_accounts, "active": active_accounts},
                "subscriptions": {"active": active_subscriptions, "failed_payments": failed_payments},
                "security": {"active_sessions": active_sessions, "failed_logins_24h": failed_logins_24h},
            },
            "subscription_distribution": [{"plan": name, "count": count} for name, count in dist],
            "recent_events": [
                {"id": x.log_id, "action": x.action_type, "status": x.action_status, "description": x.action_description, "created_at": x.created_at}
                for x in recent
            ],
        }

    def businesses(self, db: Session, q: str | None = None, status: str | None = None):
        member_count = select(BusinessUser.business_id, func.count(BusinessUser.business_user_id).label("members")).group_by(BusinessUser.business_id).subquery()
        active_sub = (
            select(Subscription.business_id, Subscription.plan_id, Subscription.status, Subscription.billing_cycle, Subscription.payment_status, Subscription.next_billing_date,
                   func.row_number().over(partition_by=Subscription.business_id, order_by=Subscription.subscription_id.desc()).label("rn"))
            .where(func.upper(Subscription.status) == "ACTIVE")
            .subquery()
        )
        stmt = (
            select(Business, func.coalesce(member_count.c.members, 0), SubscriptionPlan.plan_name, active_sub.c.billing_cycle, active_sub.c.payment_status, active_sub.c.next_billing_date)
            .outerjoin(member_count, member_count.c.business_id == Business.business_id)
            .outerjoin(active_sub, and_(active_sub.c.business_id == Business.business_id, active_sub.c.rn == 1))
            .outerjoin(SubscriptionPlan, SubscriptionPlan.plan_id == active_sub.c.plan_id)
            .order_by(Business.created_at.desc())
        )
        if q:
            stmt = stmt.where(or_(Business.name.ilike(f"%{q}%"), func.cast(Business.business_id, String).ilike(f"%{q}%")))
        if status:
            stmt = stmt.where(func.upper(Business.status) == status.upper())
        rows = db.execute(stmt.limit(250)).all()
        return [
            {"business_id": b.business_id, "name": b.name, "industry": b.industry, "status": str(b.status).upper(), "created_at": b.created_at,
             "member_count": members, "plan": plan or "NO PLAN", "billing_cycle": cycle, "payment_status": pay, "next_billing_date": nxt}
            for b, members, plan, cycle, pay, nxt in rows
        ]

    def update_business_status(self, db: Session, request: Request, business_id: int, payload: BusinessStatusUpdate):
        _, admin = _admin(request, db)
        business = db.get(Business, business_id)
        if business is None:
            raise HTTPException(404, "Business not found.")
        old = str(business.status).upper()
        business.status = payload.status
        if payload.status == "SUSPENDED":
            membership_ids = db.scalars(select(BusinessUser.business_user_id).where(BusinessUser.business_id == business_id)).all()
            sessions = db.scalars(select(AuthSession).where(AuthSession.selected_business_user_id.in_(membership_ids), AuthSession.is_active.is_(True))).all() if membership_ids else []
            now = datetime.now(timezone.utc)
            for sess in sessions:
                sess.is_active = False
                sess.logged_out_at = now
                sess.revoked_reason = "BUSINESS_SUSPENDED_BY_SYSTEM_ADMIN"
        write_admin_audit(db, admin_user_id=admin.user_id, action="BUSINESS_STATUS_UPDATED", description=f"Business #{business_id} status changed.", entity_type="BUSINESS", entity_id=business_id, old_value={"status": old}, new_value={"status": payload.status, "reason": payload.reason}, ip_address=_ip(request))
        db.commit()
        return {"business_id": business_id, "status": payload.status}

    def accounts(self, db: Session, q: str | None = None, status: str | None = None):
        membership_counts = select(BusinessUser.user_id, func.count(BusinessUser.business_user_id).label("memberships"), func.count(func.distinct(BusinessUser.business_id)).label("businesses")).group_by(BusinessUser.user_id).subquery()
        session_counts = select(AuthSession.user_id, func.count(AuthSession.session_id).label("active_sessions"), func.max(AuthSession.last_seen_at).label("last_seen")).where(AuthSession.is_active.is_(True)).group_by(AuthSession.user_id).subquery()
        stmt = (
            select(User, func.coalesce(membership_counts.c.memberships, 0), func.coalesce(membership_counts.c.businesses, 0), func.coalesce(session_counts.c.active_sessions, 0), session_counts.c.last_seen, AuthCredential.failed_login_attempt, AuthCredential.locked_until)
            .outerjoin(membership_counts, membership_counts.c.user_id == User.user_id)
            .outerjoin(session_counts, session_counts.c.user_id == User.user_id)
            .outerjoin(AuthCredential, and_(AuthCredential.user_id == User.user_id, AuthCredential.is_primary.is_(True)))
            .where(func.upper(User.account_type) != "SYSTEM_ADMIN")
            .order_by(User.created_at.desc())
        )
        if q:
            stmt = stmt.where(or_(User.email.ilike(f"%{q}%"), func.cast(User.user_id, String).ilike(f"%{q}%")))
        if status:
            stmt = stmt.where(func.upper(User.status) == status.upper())
        rows = db.execute(stmt.limit(250)).all()
        return [
            {"account_id": u.user_id, "identity": f"Account #{u.user_id}", "email": mask_email(u.email), "status": str(u.status).upper(), "business_count": businesses, "membership_count": memberships, "active_sessions": sessions, "last_seen": last_seen, "failed_login_attempts": failed or 0, "locked_until": locked, "created_at": u.created_at}
            for u, memberships, businesses, sessions, last_seen, failed, locked in rows
        ]

    def account_action(self, db: Session, request: Request, user_id: int, action: str, payload: AccountActionRequest):
        _, admin = _admin(request, db)
        user = db.get(User, user_id)
        if user is None or str(user.account_type).upper() == "SYSTEM_ADMIN":
            raise HTTPException(404, "Business user account not found.")
        credential = db.scalar(select(AuthCredential).where(AuthCredential.user_id == user_id, AuthCredential.is_primary.is_(True)))
        old = {"status": user.status, "locked_until": credential.locked_until.isoformat() if credential and credential.locked_until else None}
        now = datetime.now(timezone.utc)
        if action == "suspend":
            user.status = "SUSPENDED"
            session_security.revoke_all_active_sessions(db, user_id=user_id, reason="ACCOUNT_SUSPENDED_BY_SYSTEM_ADMIN")
        elif action == "reactivate":
            user.status = "ACTIVE"
        elif action == "lock":
            if credential is None: raise HTTPException(409, "Password credential not found.")
            credential.locked_until = now + timedelta(days=3650)
            session_security.revoke_all_active_sessions(db, user_id=user_id, reason="ACCOUNT_LOCKED_BY_SYSTEM_ADMIN")
        elif action == "unlock":
            if credential is None: raise HTTPException(409, "Password credential not found.")
            credential.locked_until = None
            credential.failed_login_attempt = 0
        elif action == "revoke-sessions":
            session_security.revoke_all_active_sessions(db, user_id=user_id, reason="REVOKED_BY_SYSTEM_ADMIN")
        else:
            raise HTTPException(400, "Unsupported account action.")
        write_admin_audit(db, admin_user_id=admin.user_id, action=f"ACCOUNT_{action.upper().replace('-', '_')}", description=f"System administrator performed {action} on Account #{user_id}.", entity_type="ACCOUNT", entity_id=user_id, old_value=old, new_value={"reason": payload.reason}, ip_address=_ip(request))
        db.commit()
        return {"account_id": user_id, "action": action, "status": user.status}

    def plans(self, db: Session):
        rows = db.scalars(select(SubscriptionPlan).order_by(SubscriptionPlan.plan_id)).all()
        active_counts = dict(db.execute(select(Subscription.plan_id, func.count(Subscription.subscription_id)).where(func.upper(Subscription.status) == "ACTIVE").group_by(Subscription.plan_id)).all())
        return [{"plan_id": p.plan_id, "plan_name": p.plan_name, "plan_description": p.plan_description, "planfeatures": p.planfeatures or {}, "planpricing": p.planpricing or {}, "is_active": (p.planfeatures or {}).get("is_active", True) is not False, "active_subscriptions": active_counts.get(p.plan_id, 0), "created_at": p.created_at} for p in rows]

    def create_plan(self, db: Session, request: Request, payload: PlanCreate):
        _, admin = _admin(request, db)
        features = dict(payload.planfeatures or {})
        features["is_active"] = payload.is_active
        row = SubscriptionPlan(plan_name=payload.plan_name.strip().upper(), plan_description=payload.plan_description, planfeatures=features, planpricing=payload.planpricing)
        db.add(row); db.flush()
        write_admin_audit(db, admin_user_id=admin.user_id, action="SUBSCRIPTION_PLAN_CREATED", description=f"Subscription plan {row.plan_name} created.", entity_type="SUBSCRIPTION_PLAN", entity_id=row.plan_id, new_value={"plan_name": row.plan_name, "pricing": row.planpricing, "is_active": payload.is_active}, ip_address=_ip(request))
        db.commit(); db.refresh(row)
        return {"plan_id": row.plan_id, "plan_name": row.plan_name}

    def update_plan(self, db: Session, request: Request, plan_id: int, payload: PlanUpdate):
        _, admin = _admin(request, db)
        row = db.get(SubscriptionPlan, plan_id)
        if row is None: raise HTTPException(404, "Subscription plan not found.")
        old = {"plan_name": row.plan_name, "plan_description": row.plan_description, "planfeatures": row.planfeatures, "planpricing": row.planpricing}
        if payload.plan_name is not None: row.plan_name = payload.plan_name.strip().upper()
        if payload.plan_description is not None: row.plan_description = payload.plan_description
        if payload.planfeatures is not None: row.planfeatures = payload.planfeatures
        if payload.planpricing is not None: row.planpricing = payload.planpricing
        if payload.is_active is not None:
            f = dict(row.planfeatures or {}); f["is_active"] = payload.is_active; row.planfeatures = f
        write_admin_audit(db, admin_user_id=admin.user_id, action="SUBSCRIPTION_PLAN_UPDATED", description=f"Subscription plan #{plan_id} updated.", entity_type="SUBSCRIPTION_PLAN", entity_id=plan_id, old_value=old, new_value={"plan_name": row.plan_name, "planfeatures": row.planfeatures, "planpricing": row.planpricing}, ip_address=_ip(request))
        db.commit()
        return {"plan_id": plan_id, "plan_name": row.plan_name}

    def subscriptions(self, db: Session):
        rows = db.execute(select(Subscription, Business.name, SubscriptionPlan.plan_name).join(Business, Business.business_id == Subscription.business_id).join(SubscriptionPlan, SubscriptionPlan.plan_id == Subscription.plan_id).order_by(Subscription.subscription_id.desc()).limit(300)).all()
        return [{"subscription_id": s.subscription_id, "business_id": s.business_id, "business_name": name, "plan": plan, "status": s.status, "billing_cycle": s.billing_cycle, "payment_status": s.payment_status, "start_date": s.start_date, "end_date": s.end_date, "next_billing_date": s.next_billing_date, "auto_renew": s.auto_renew, "cancel_at_period_end": s.cancel_at_period_end} for s, name, plan in rows]

    def cancel_subscription(self, db: Session, request: Request, subscription_id: int, reason: str | None = None):
        _, admin = _admin(request, db)
        row = db.get(Subscription, subscription_id)
        if row is None:
            raise HTTPException(404, "Subscription not found.")
        old = {"status": row.status, "auto_renew": row.auto_renew, "end_date": row.end_date.isoformat() if row.end_date else None}
        row.status = "CANCELLED"
        row.auto_renew = False
        row.cancel_at_period_end = False
        row.end_date = date.today()
        write_admin_audit(db, admin_user_id=admin.user_id, action="SUBSCRIPTION_CANCELLED", description=f"Subscription #{subscription_id} cancelled by system administrator.", entity_type="SUBSCRIPTION", entity_id=subscription_id, old_value=old, new_value={"status": "CANCELLED", "reason": reason}, ip_address=_ip(request))
        db.commit()
        return {"subscription_id": subscription_id, "status": row.status}

    def billing(self, db: Session):
        rows = db.execute(select(FinancialTransaction, Business.name).join(Business, Business.business_id == FinancialTransaction.business_id).where(FinancialTransaction.transaction_type == "SUBSCRIPTION_PAYMENT").order_by(FinancialTransaction.created_at.desc()).limit(300)).all()
        out=[]
        for tx, name in rows:
            data=tx.transaction_data or {}
            out.append({"transaction_id": tx.transaction_id, "business_id": tx.business_id, "business_name": name, "date": tx.transaction_date, "amount": tx.transaction_amount, "status": tx.status, "method": tx.transaction_method, "plan": data.get("target_plan_name") or data.get("plan_name"), "billing_cycle": data.get("billing_cycle"), "receipt": data.get("receipt_number"), "payment_reference": data.get("checkout_id")})
        return out

    def configuration_catalog(self, db: Session):
        catalog = load_catalog()
        return {
            "version": catalog.get("version", 1),
            "feature_tags": catalog.get("feature_tags", []),
            "ai_tags": catalog.get("ai_tags", []),
            "permission_tags": catalog.get("permission_tags", []),
            "role_tags": catalog.get("role_tags", []),
            "role_profiles": catalog.get("role_profiles", []),
        }

    @staticmethod
    def _catalog_payload(kind: str, payload) -> dict:
        data = payload.model_dump(exclude_none=True)
        kind = str(kind or "").upper()
        if kind == "ROLE_PROFILE":
            role = str(data.get("role") or "EMPLOYEE").upper()
            if role not in {"EMPLOYEE", "PARTNER"}:
                raise HTTPException(400, "Role profiles may only target EMPLOYEE or PARTNER.")
            data["role"] = role
            known_permissions = {str(x.get("key", "")).upper() for x in catalog_tags("PERMISSION") if x.get("key")}
            requested = [str(x).upper().strip() for x in data.get("permissions", []) if str(x).strip()]
            unknown = sorted(set(requested) - known_permissions)
            if unknown:
                raise HTTPException(400, "Unknown permission tag(s): " + ", ".join(unknown))
            data["permissions"] = sorted(set(requested))
        elif kind == "PERMISSION":
            data["roles"] = sorted({str(x).upper() for x in data.get("roles", []) if str(x).strip()})
        elif kind == "FEATURE":
            value_type = str(data.get("value_type") or "boolean").lower()
            if value_type not in {"boolean", "number", "text"}:
                raise HTTPException(400, "Feature value_type must be boolean, number or text.")
            data["value_type"] = value_type
        elif kind == "AI":
            group = str(data.get("group") or "MODEL").upper()
            if group not in {"MODEL", "INSIGHT"}:
                raise HTTPException(400, "AI tag group must be MODEL or INSIGHT.")
            data["group"] = group
        elif kind == "ROLE":
            # Core business role semantics are intentionally fixed. Existing
            # role labels/descriptions may be edited, but new executable core
            # roles are not introduced from the UI.
            key = normalize_key(kind, data.get("key") or "")
            if key not in {"OWNER", "PARTNER", "EMPLOYEE"}:
                raise HTTPException(400, "Core role keys are limited to OWNER, PARTNER and EMPLOYEE. Create a Role Profile for custom roles.")
            data["key"] = key
        return data

    def create_catalog_tag(self, db: Session, request: Request, kind: str, payload: CatalogTagCreate):
        _, admin = _admin(request, db)
        kind = str(kind or "").upper()
        data = self._catalog_payload(kind, payload)
        try:
            row = upsert_tag(kind, data)
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc
        write_admin_audit(db, admin_user_id=admin.user_id, action="PLATFORM_TAG_CREATED", description=f"{kind} tag {row.get('key')} created.", entity_type="PLATFORM_TAG", entity_id=None, new_value={"kind": kind, "tag": row}, ip_address=_ip(request))
        db.commit()
        return row

    def update_catalog_tag(self, db: Session, request: Request, kind: str, key: str, payload: CatalogTagUpdate):
        _, admin = _admin(request, db)
        kind = str(kind or "").upper()
        existing = None
        for item in catalog_tags(kind):
            if str(item.get("key", "")).upper() == str(key).upper():
                existing = dict(item)
                break
        if existing is None:
            raise HTTPException(404, "Platform tag not found.")
        merged = dict(existing)
        merged.update(payload.model_dump(exclude_none=True))
        data = self._catalog_payload(kind, CatalogTagCreate(**{
            "key": merged.get("key", key),
            "label": merged.get("label") or merged.get("key", key),
            "category": merged.get("category"),
            "description": merged.get("description"),
            "active": merged.get("active", True),
            "value_type": merged.get("value_type"),
            "default": merged.get("default"),
            "group": merged.get("group"),
            "roles": merged.get("roles", []),
            "role": merged.get("role"),
            "permissions": merged.get("permissions", []),
        }))
        try:
            row = upsert_tag(kind, data, original_key=key)
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc
        write_admin_audit(db, admin_user_id=admin.user_id, action="PLATFORM_TAG_UPDATED", description=f"{kind} tag {key} updated.", entity_type="PLATFORM_TAG", entity_id=None, old_value={"kind": kind, "tag": existing}, new_value={"kind": kind, "tag": row}, ip_address=_ip(request))
        db.commit()
        return row

    def delete_catalog_tag(self, db: Session, request: Request, kind: str, key: str):
        _, admin = _admin(request, db)
        kind = str(kind or "").upper()
        existing = next((dict(x) for x in catalog_tags(kind) if str(x.get("key", "")).upper() == str(key).upper()), None)
        if existing is None:
            raise HTTPException(404, "Platform tag not found.")
        if kind == "PERMISSION":
            used = [x.get("key") for x in catalog_tags("ROLE_PROFILE") if str(key).upper() in {str(p).upper() for p in x.get("permissions", [])}]
            if used:
                raise HTTPException(409, "Permission tag is used by role profile(s): " + ", ".join(sorted(map(str, used))))
        try:
            delete_tag(kind, key)
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc
        write_admin_audit(db, admin_user_id=admin.user_id, action="PLATFORM_TAG_DELETED", description=f"{kind} tag {key} deleted.", entity_type="PLATFORM_TAG", entity_id=None, old_value={"kind": kind, "tag": existing}, ip_address=_ip(request))
        db.commit()
        return {"kind": kind, "key": key, "deleted": True}

    def taxes(self, db: Session):
        taxes = db.scalars(select(Tax).order_by(Tax.tax_code)).all()
        out=[]
        for tax in taxes:
            rate=db.scalar(select(TaxRateVersion).where(TaxRateVersion.tax_id==tax.tax_id, TaxRateVersion.is_current.is_(True)).order_by(TaxRateVersion.effective_from.desc()))
            out.append({"tax_id": tax.tax_id, "tax_name": tax.tax_name, "tax_code": tax.tax_code, "tax_type": tax.tax_type, "description": tax.description, "applicable_to": tax.applicable_to, "is_active": tax.is_active, "current_rate": float(rate.rate_percentage) if rate else None, "effective_from": rate.effective_from if rate else None})
        return out

    def create_tax(self, db: Session, request: Request, payload: TaxCreate):
        _, admin = _admin(request, db)
        if db.scalar(select(Tax).where(func.upper(Tax.tax_code)==payload.tax_code.upper())):
            raise HTTPException(409, "Tax code already exists.")
        row=Tax(tax_name=payload.tax_name, tax_code=payload.tax_code.upper(), tax_type=payload.tax_type.upper(), description=payload.description, applicable_to=payload.applicable_to, is_active=True, created_by=admin.user_id)
        db.add(row); db.flush()
        write_admin_audit(db, admin_user_id=admin.user_id, action="TAX_CREATED", description=f"Tax {row.tax_code} created.", entity_type="TAX", entity_id=row.tax_id, new_value={"tax_code": row.tax_code, "tax_name": row.tax_name}, ip_address=_ip(request))
        db.commit(); return {"tax_id": row.tax_id, "tax_code": row.tax_code}

    def add_tax_rate(self, db: Session, request: Request, tax_id: int, payload: TaxRateCreate):
        _, admin = _admin(request, db)
        tax=db.get(Tax,tax_id)
        if tax is None: raise HTTPException(404,"Tax not found.")
        try: eff=date.fromisoformat(payload.effective_from)
        except ValueError: raise HTTPException(400,"effective_from must be YYYY-MM-DD.")
        current=db.scalars(select(TaxRateVersion).where(TaxRateVersion.tax_id==tax_id, TaxRateVersion.is_current.is_(True)).with_for_update()).all()
        for r in current:
            r.is_current=False
            if r.effective_to is None or r.effective_to >= eff:
                r.effective_to=eff-timedelta(days=1)
        row=TaxRateVersion(tax_id=tax_id, rate_percentage=payload.rate_percentage, effective_from=eff, effective_to=None, is_active=True, is_current=True, created_by=admin.user_id)
        db.add(row); db.flush()
        write_admin_audit(db, admin_user_id=admin.user_id, action="TAX_RATE_PUBLISHED", description=f"New {tax.tax_code} rate published.", entity_type="TAX", entity_id=tax_id, new_value={"rate_percentage": payload.rate_percentage, "effective_from": payload.effective_from, "notes": payload.notes}, ip_address=_ip(request))
        db.commit(); return {"tax_rate_id": row.tax_rate_id, "tax_id": tax_id, "rate_percentage": float(row.rate_percentage), "effective_from": row.effective_from}

    def tax_candidates(self, db: Session):
        rows=db.scalars(select(TaxUpdateCandidate).order_by(TaxUpdateCandidate.detected_at.desc()).limit(200)).all()
        return [{"candidate_id": r.candidate_id, "tax_code": r.tax_code, "document_title": r.document_title, "source_url": r.source_url, "published_date": r.published_date, "status": r.status, "detected_at": r.detected_at, "reviewed_at": r.reviewed_at, "review_notes": r.review_notes} for r in rows]

    def review_candidate(self, db: Session, request: Request, candidate_id: int, payload: CandidateReview):
        _, admin=_admin(request,db)
        row=db.get(TaxUpdateCandidate,candidate_id)
        if row is None: raise HTTPException(404,"Tax update candidate not found.")
        old=row.status
        row.status=payload.decision
        row.reviewed_at=datetime.now(timezone.utc)
        row.reviewed_by=admin.user_id
        row.review_notes=payload.review_notes
        write_admin_audit(db,admin_user_id=admin.user_id,action="TAX_CANDIDATE_REVIEWED",description=f"Tax update candidate #{candidate_id} reviewed.",entity_type="TAX_UPDATE_CANDIDATE",entity_id=candidate_id,old_value={"status":old},new_value={"status":payload.decision,"review_notes":payload.review_notes},ip_address=_ip(request))
        db.commit(); return {"candidate_id":candidate_id,"status":row.status}

    def security_sessions(self, db: Session):
        rows=db.execute(select(AuthSession,User.email,User.account_type).join(User,User.user_id==AuthSession.user_id).where(AuthSession.session_type!="SYSTEM_ADMIN").order_by(AuthSession.created_at.desc()).limit(250)).all()
        return [{"session_id":s.session_id,"account_id":s.user_id,"email":mask_email(email),"session_type":s.session_type,"is_active":s.is_active,"created_at":s.created_at,"last_seen_at":s.last_seen_at,"expires_at":s.expires_at,"ip_address":s.ip_address,"device":(s.device_info or {}).get("user_agent"),"revoked_reason":s.revoked_reason} for s,email,_ in rows]

    def security_events(self, db: Session):
        rows=db.scalars(select(ActivityLog).where(or_(ActivityLog.action_type.like("LOGIN_%"),ActivityLog.action_type.like("SESSION_%"),ActivityLog.action_type.like("SYSTEM_ADMIN_%"))).order_by(ActivityLog.created_at.desc()).limit(300)).all()
        return [{"id":r.log_id,"action":r.action_type,"status":r.action_status,"description":r.action_description,"ip_address":r.ip_address,"created_at":r.created_at,"failure_reason":r.failure_reason} for r in rows]

    def audit(self, db: Session):
        rows=db.scalars(select(ActivityLog).where(ActivityLog.action_type.like("SYSTEM_ADMIN_%")).order_by(ActivityLog.created_at.desc()).limit(300)).all()
        return [{"id":r.log_id,"action":r.action_type,"status":r.action_status,"description":r.action_description,"entity_type":r.entity_type,"entity_id":r.entity_id,"old_value":r.old_value,"new_value":r.new_value,"ip_address":r.ip_address,"created_at":r.created_at} for r in rows]

    def ml_models(self, db: Session):
        # The ML service owns model artifacts and training. System Administration
        # exposes read-only operational metadata; model training stays outside the web app.
        payload = MLClient(timeout=30.0).admin_models()
        return payload.get("models", []) if isinstance(payload, dict) else []

    def ml_model(self, db: Session, model_id: str):
        payload = MLClient(timeout=30.0).admin_model(model_id.upper())
        return payload.get("model") if isinstance(payload, dict) else payload

    def ai_runs(self, db: Session):
        rows=db.execute(select(AIModelRun,Business.name).join(Business,Business.business_id==AIModelRun.business_id).order_by(AIModelRun.created_at.desc()).limit(250)).all()
        summary=db.execute(select(AIModelRun.status,func.count(AIModelRun.run_id)).group_by(AIModelRun.status)).all()
        return {"summary":[{"status":s,"count":c} for s,c in summary],"runs":[{"run_id":r.run_id,"business_id":r.business_id,"business_name":name,"prediction_type":r.prediction_type,"domain":r.domain,"status":r.status,"model_name":r.model_name,"model_version":r.model_version,"duration_ms":r.duration_ms,"created_at":r.created_at,"completed_at":r.completed_at,"error_message":r.error_message} for r,name in rows]}

service=SystemAdminService()
