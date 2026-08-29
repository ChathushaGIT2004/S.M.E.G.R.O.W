from pathlib import Path
import sys

BACKEND = Path(__file__).resolve().parent.parent
PROJECT = BACKEND.parent
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))


def test_invitation_schema_normalizes_member_roles():
    from app.domains.business.admin.schema import InvitationCreate

    emp = InvitationCreate(name=" Kass ", email="kass@example.com", role="employee")
    assert emp.name == "Kass"
    assert emp.role == "EMPLOYEE"
    assert emp.permission_profile == "BASIC"
    assert emp.employment_type == "FULL_TIME"

    partner = InvitationCreate(name="Partner", email="p@example.com", role="partner")
    assert partner.role == "PARTNER"
    assert partner.permission_profile == "OPERATIONAL_PARTNER"
    assert partner.employment_type is None


def test_dynamic_permission_profiles_are_real_and_owner_sensitive_permissions_are_not_assignable():
    from app.domains.hr.permissions import (
        ASSIGNABLE_EMPLOYEE_PERMISSIONS,
        ASSIGNABLE_PARTNER_PERMISSIONS,
        resolve_member_permissions,
    )

    cashier = resolve_member_permissions("EMPLOYEE", "CASHIER", {})
    assert "SALES_DOCUMENTS_CREATE" in cashier
    assert "BUSINESS_ADMIN_CREATE" not in cashier

    partner = resolve_member_permissions("PARTNER", "FULL_PARTNER", {})
    assert "BUSINESS_ADMIN_READ" in partner
    assert "BUSINESS_ADMIN_CREATE" not in partner
    assert "SUBSCRIPTIONS_UPDATE" not in partner
    assert "BUSINESS_ADMIN_CREATE" not in ASSIGNABLE_EMPLOYEE_PERMISSIONS
    assert "BUSINESS_ADMIN_CREATE" not in ASSIGNABLE_PARTNER_PERMISSIONS


def test_security_uses_membership_permission_profile_for_partner_and_employee():
    source = (BACKEND / "app/security/permission_security.py").read_text(encoding="utf-8")
    assert 'role in {"PARTNER", "EMPLOYEE"}' in source
    assert "resolve_member_permissions" in source
    assert "permission_profile" in source
    assert "permission_overrides" in source


def test_membership_model_and_upgrade_include_primary_owner_and_invitation_lifecycle():
    model = (BACKEND / "app/models/business_user.py").read_text(encoding="utf-8")
    init_db = (BACKEND / "app/core/init_db.py").read_text(encoding="utf-8")
    invitation = (BACKEND / "app/models/business_invitation.py").read_text(encoding="utf-8")
    for field in ("is_primary_owner", "invited_by", "invited_at", "accepted_at"):
        assert field in model
        assert field in init_db
    assert 'status = Column(String(30)' in invitation
    assert "token_hash" in invitation
    assert "permission_overrides" in invitation


def test_business_creator_is_primary_owner():
    source = (BACKEND / "app/domains/business/businesses/service.py").read_text(encoding="utf-8")
    assert "is_primary_owner=True" in source
    assert "accepted_at=datetime.now(timezone.utc)" in source


def test_primary_owner_protection_and_transfer_are_implemented():
    source = (BACKEND / "app/domains/business/admin/service.py").read_text(encoding="utf-8")
    assert "_require_primary_owner" in source
    assert "Transfer primary ownership before suspending or removing the primary owner" in source
    assert "PRIMARY_OWNERSHIP_TRANSFER" in source
    assert "target.is_primary_owner = True" in source


def test_invitation_uses_hash_only_and_public_accept_activation():
    source = (BACKEND / "app/domains/business/admin/service.py").read_text(encoding="utf-8")
    assert "secrets.token_urlsafe(32)" in source
    assert "hashlib.sha256" in source
    assert "token_hash=_token_hash(raw_token)" in source
    assert 'member.status = "ACTIVE"' in source
    assert 'invitation.status = "ACCEPTED"' in source


def test_public_invitation_security_and_routes_are_registered():
    middleware = (BACKEND / "app/security/middleware.py").read_text(encoding="utf-8")
    main = (BACKEND / "app/main.py").read_text(encoding="utf-8")
    api_router = (BACKEND / "app/api/router.py").read_text(encoding="utf-8")
    assert "/public/business-invitations/" in middleware
    assert "public_business_invitation_router" in main
    assert "business_admin_router" in api_router


def test_business_admin_frontend_has_required_workflows():
    html = (PROJECT / "frontend 2/src/pageData.js").read_text(encoding="utf-8")
    js = (PROJECT / "frontend 2/public/legacy/js/business-admin.js").read_text(encoding="utf-8")
    invite = (PROJECT / "frontend 2/src/pageData.js").read_text(encoding="utf-8")
    assert '"bodyPage":"business-admin"' in html
    for label in ("Business", "People", "Payroll", "Requests", "Access", "Activity"):
        assert label in js
    for action in ("suspend", "reactivate", "remove", "ownership/transfer", "permissions"):
        assert action in js
    assert "My Account" in js
    assert "Personal identity is user-owned" in js
    assert "Accept Invitation" in (PROJECT / "frontend 2/public/legacy/js/business-invitation.js").read_text(encoding="utf-8")
    assert "Business Invitation" in invite


def test_hr_path_permissions_are_resolved_to_domain_actions():
    from app.security.permission_resolver import permission_resolver

    assert permission_resolver.resolve("hr", "GET", "/api/hr/config") == "HR_CONFIG_READ"
    assert permission_resolver.resolve("hr", "GET", "/api/hr/employees/me") == "HR_EMPLOYEES_SELF_READ"
    assert permission_resolver.resolve("hr", "POST", "/api/hr/requests") == "HR_REQUESTS_CREATE"
