from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
PROJECT = BACKEND.parent


def test_user_profile_email_is_read_only_and_profile_media_fields_exist():
    from app.domains.identity.users.schema import UserUpdate

    assert "email" not in UserUpdate.model_fields
    assert "status" not in UserUpdate.model_fields
    assert {"name", "phone", "address", "nic", "dob", "bank_acc_no"}.issubset(UserUpdate.model_fields)

    model = (BACKEND / "app/models/user.py").read_text(encoding="utf-8")
    init_db = (BACKEND / "app/core/init_db.py").read_text(encoding="utf-8")
    assert "profile_image_url" in model
    assert "address = Column" in model
    assert "profile_image_url VARCHAR(1000)" in init_db
    assert "address VARCHAR(500)" in init_db


def test_my_account_is_registered_and_available_to_every_active_member_role():
    api = (BACKEND / "app/api/router.py").read_text(encoding="utf-8")
    business_security = (BACKEND / "app/security/business_security.py").read_text(encoding="utf-8")
    permissions = (BACKEND / "app/domains/hr/permissions.py").read_text(encoding="utf-8")
    router = (BACKEND / "app/domains/identity/account/router.py").read_text(encoding="utf-8")

    assert "my_account_router" in api
    assert '"my-account"' in business_security
    assert "MEMBER_SELF_PERMISSIONS" in permissions
    for permission in ("MY_ACCOUNT_READ", "MY_ACCOUNT_UPDATE", "MY_ACCOUNT_CREATE", "MY_ACCOUNT_DELETE"):
        assert permission in permissions
    for path in ("/summary", "/profile", "/access", "/payments", "/requests", "/messages"):
        assert path in router


def test_business_admin_no_longer_edits_personal_user_identity():
    from app.domains.business.admin.schema import MemberProfileUpdate

    personal = {"name", "email", "phone", "nic", "dob", "bank_acc_no", "profile_image_url"}
    assert personal.isdisjoint(MemberProfileUpdate.model_fields)
    assert {"employment_type", "designation", "department", "salary", "overtime", "allowances"}.issubset(MemberProfileUpdate.model_fields)


def test_targeted_member_messages_are_connected_to_requests_payroll_and_access():
    notifications = (BACKEND / "app/domains/reporting/notifications/service.py").read_text(encoding="utf-8")
    requests = (BACKEND / "app/domains/hr/requests/record_service.py").read_text(encoding="utf-8")
    payroll = (BACKEND / "app/domains/hr/payroll/record_service.py").read_text(encoding="utf-8")
    admin = (BACKEND / "app/domains/business/admin/service.py").read_text(encoding="utf-8")

    assert "def send_to_member" in notifications
    assert 'notification_type="REQUEST_DECISION"' in requests
    assert 'notification_type="NEW_MEMBER_REQUEST"' in requests
    assert 'notification_type="PAYROLL_APPROVED"' in payroll
    assert 'notification_type="PAYROLL_PAID"' in payroll
    assert 'notification_type="ACCESS_UPDATED"' in admin


def test_primary_owner_soft_delete_preserves_history_but_disables_access():
    schema = (BACKEND / "app/domains/business/admin/schema.py").read_text(encoding="utf-8")
    service = (BACKEND / "app/domains/business/admin/service.py").read_text(encoding="utf-8")
    router = (BACKEND / "app/domains/business/admin/router.py").read_text(encoding="utf-8")

    assert "BusinessDeleteRequest" in schema
    assert "confirmation_name" in schema
    assert "def delete_business" in service
    assert "_require_primary_owner" in service
    assert 'business.status = "DELETED"' in service
    assert 'member.status = "REMOVED"' in service
    assert 'session.revoked_reason = "BUSINESS_DELETED"' in service
    assert '"/business/delete"' in router


def test_frontend_has_two_clear_user_and_owner_experiences():
    core = (PROJECT / "frontend/public/legacy/js/core.js").read_text(encoding="utf-8")
    account_html = (PROJECT / "frontend/src/features/workspace/pages.js").read_text(encoding="utf-8")
    account_js = (PROJECT / "frontend/public/legacy/js/my-account.js").read_text(encoding="utf-8")
    admin_js = (PROJECT / "frontend/public/legacy/js/business-admin.js").read_text(encoding="utf-8")
    team = (PROJECT / "frontend/src/features/business/pages.js").read_text(encoding="utf-8")

    assert '["/my-account","my-account"' in core
    assert "Team & Payroll" not in core
    assert '"bodyPage":"my-account"' in account_html
    for label in ("Profile", "My Access", "My Payments", "My Requests", "Messages"):
        assert label in account_js
    for label in ("Business", "People", "Payroll", "Requests", "Access", "Activity"):
        assert label in admin_js
    assert "Personal identity is user-owned" in admin_js
    assert "/business-admin?tab=people" in team
    assert "/my-account" in admin_js


def test_personal_messages_are_not_exposed_by_business_alerts():
    notifications = (BACKEND / "app/domains/reporting/notifications/service.py").read_text(encoding="utf-8")
    my_account = (BACKEND / "app/domains/identity/account/service.py").read_text(encoding="utf-8")
    assert "Notification.business_user_id.is_(None)" in notifications
    assert "Notification.business_user_id == business_user_id" in my_account

