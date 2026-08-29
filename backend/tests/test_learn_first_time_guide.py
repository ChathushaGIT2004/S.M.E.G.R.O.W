
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
PROJECT = BACKEND.parent


def test_business_membership_tracks_role_aware_onboarding():
    model = (BACKEND / "app/models/business_user.py").read_text(encoding="utf-8")
    init_db = (BACKEND / "app/core/init_db.py").read_text(encoding="utf-8")
    migration = (BACKEND / "migrations/2026_08_25_first_time_guide.sql").read_text(encoding="utf-8")

    for name in ("onboarding_completed", "onboarding_completed_at", "onboarding_version"):
        assert name in model
        assert name in init_db
        assert name in migration


def test_my_account_exposes_onboarding_status_and_completion():
    schema = (BACKEND / "app/domains/identity/account/schema.py").read_text(encoding="utf-8")
    service = (BACKEND / "app/domains/identity/account/service.py").read_text(encoding="utf-8")
    router = (BACKEND / "app/domains/identity/account/router.py").read_text(encoding="utf-8")

    assert "class MyOnboardingRead" in schema
    assert "def onboarding_status" in service
    assert "def complete_onboarding" in service
    assert "_onboarding_steps" in service
    assert '@router.get("/onboarding"' in router
    assert '@router.post("/onboarding/complete"' in router


def test_onboarding_is_role_aware():
    from app.domains.identity.account.service import MyAccountService

    owner = MyAccountService._onboarding_steps("OWNER", True)
    partner = MyAccountService._onboarding_steps("PARTNER", False)
    employee = MyAccountService._onboarding_steps("EMPLOYEE", False)

    assert len(owner) >= 6
    assert len(partner) >= 4
    assert len(employee) >= 4
    assert any("capital" in x.lower() for x in owner)
    assert any("permissions" in x.lower() for x in partner)
    assert any("payments" in x.lower() for x in employee)


def test_learn_page_is_permanent_and_first_login_redirect_is_safe():
    core = (PROJECT / "frontend/public/legacy/js/core.js").read_text(encoding="utf-8")
    html = (PROJECT / "frontend/src/features/public/pages.js").read_text(encoding="utf-8")
    js = (PROJECT / "frontend/public/legacy/js/learn.js").read_text(encoding="utf-8")

    assert '["/learn","learn"' in core
    assert "checkFirstTimeGuide" in core
    assert 'state.page==="learn"' in core
    assert 'location.href="/learn?welcome=1"' in core
    assert '"bodyPage":"learn"' in html
    assert "Business Glossary" in js
    assert "Accounting Made Simple" in js
    assert "Capital is not revenue" in js
    assert "Profit is not the same as cash" in js
    assert "Debit & Credit" in js


def test_first_time_guide_can_be_completed_and_revisited():
    js = (PROJECT / "frontend/public/legacy/js/learn.js").read_text(encoding="utf-8")
    assert '"/my-account/onboarding/complete"' in js
    assert "Restart My Guide" in js
    assert "Skip introduction" in js
    assert 'location.href="/dashboard"' in js
