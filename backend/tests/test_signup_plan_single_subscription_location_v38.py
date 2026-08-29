from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend 2"


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_plan_catalogue_is_public_for_onboarding():
    security = read("backend/app/security/public_security.py")
    assert '("GET", "/api/subscription-plans")' in security


def test_main_navigation_has_no_subscription_entry():
    core = read("frontend 2/public/legacy/js/core.js")
    assert '["/subscription","subscription"' not in core
    assert '["/business-admin","business-admin"' in core


def test_old_subscription_route_redirects_to_business_admin_tab():
    pages = read("frontend 2/src/features/subscriptions/pages.js")
    assert "'/subscription'" in pages
    assert "/business-admin?tab=subscription" in pages


def test_business_admin_mounts_full_shared_subscription_manager():
    admin = read("frontend 2/public/legacy/js/business-admin.js")
    page_data = read("frontend 2/src/pageData.js")
    manager = read("frontend 2/public/legacy/js/subscription.js")
    assert "SMESubscriptionManager" in admin
    assert "manager.mount(panel)" in admin
    assert '"subscription.js","business-admin.js"' in page_data
    assert "window.SMESubscriptionManager={mount,load}" in manager


def test_new_business_selects_plan_after_creation_and_continues_to_checkout():
    auth = read("frontend 2/public/legacy/js/auth.js")
    page_data = read("frontend 2/src/pageData.js")
    assert "Choose a subscription plan before creating the business." not in auth
    assert 'await openSignupPlanStep("POST_BUSINESS",{reset:true});' in auth
    assert "startNewBusinessSubscription(pendingSignupContext)" in auth
    assert "completeSignupCheckout" in auth
    assert "finishSubscriptionLater" in auth
    assert 'id=\\"signupPlanGrid\\"' in page_data
    assert 'id=\\"signupSubscriptionCheckout\\"' in page_data
    assert "Business Administration → Subscription" in page_data


def test_no_database_migration_needed_for_v38_frontend_flow():
    # V3.8 reuses existing subscription plans/subscriptions/financial_transactions.
    migrations = list((ROOT / "backend/migrations").glob("*v38*"))
    assert migrations == []
