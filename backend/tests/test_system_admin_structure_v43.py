from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app"


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def test_system_admin_domain_is_registered():
    api = read("app/api/router.py")
    assert "system_admin_router" in api
    assert "app.domains.system_admin.router" in api


def test_admin_auth_is_password_plus_otp_and_separate_session():
    auth = read("app/domains/system_admin/auth_router.py")
    sessions = read("app/security/session_security.py")
    assert 'verification_type="SYSTEM_ADMIN_LOGIN"' in auth
    assert '"/verify-otp"' in auth
    assert 'session_type="SYSTEM_ADMIN"' in sessions
    assert "create_system_admin_session" in sessions


def test_admin_identity_column_has_no_new_table():
    user = read("app/models/user.py")
    init_db = read("app/core/init_db.py")
    assert "account_type = Column" in user
    assert "ALTER TABLE users ADD COLUMN IF NOT EXISTS account_type" in init_db
    assert "__tablename__ = \"system_admin" not in "\n".join(p.read_text(errors="ignore") for p in (APP / "models").glob("*.py"))


def test_normal_business_login_rejects_system_admin_identity():
    password = read("app/domains/identity/authentication/login_service.py")
    email = read("app/domains/identity/authentication/email_login_service.py")
    assert "system_admin_portal_required" in password
    assert "system_admin_portal_required" in email


def test_admin_api_has_no_private_business_record_routes():
    router = read("app/domains/system_admin/router.py")
    forbidden = ["/customers", "/suppliers", "/sales", "/payroll", "/journal", "/expenses", "/documents"]
    for value in forbidden:
        assert value not in router


def test_account_view_is_masked_and_excludes_private_fields():
    service = read("app/domains/system_admin/service.py")
    security = read("app/domains/system_admin/security.py")
    assert "mask_email" in service
    assert "def mask_email" in security
    # System-admin account projection must not return these private User columns.
    account_slice = service[service.index("def accounts"):service.index("def account_action")]
    for field in ["u.nic", "u.address", "u.phone", "u.bank_acc_no", "u.dob"]:
        assert field not in account_slice


def test_subscription_and_tax_administration_are_audited():
    service = read("app/domains/system_admin/service.py")
    assert "SUBSCRIPTION_PLAN_UPDATED" in service
    assert "SUBSCRIPTION_CANCELLED" in service
    assert "TAX_RATE_PUBLISHED" in service
    assert "TAX_CANDIDATE_REVIEWED" in service


def test_react_admin_is_separate_application():
    root = ROOT.parent / "system-admin"
    assert (root / "package.json").exists()
    app = (root / "src/App.jsx").read_text(encoding="utf-8")
    assert "System Administration" in app
    assert "/system-admin/auth/login" in app
    assert "/system-admin/dashboard" in app
    assert "Privacy boundary" in app
