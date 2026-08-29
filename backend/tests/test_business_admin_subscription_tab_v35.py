from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ADMIN_JS = ROOT / "frontend 2" / "public" / "legacy" / "js" / "business-admin.js"
CORE_JS = ROOT / "frontend 2" / "public" / "legacy" / "js" / "core.js"
ROUTES = ROOT / "frontend 2" / "src" / "routes.js"
SUB_JS = ROOT / "frontend 2" / "public" / "legacy" / "js" / "subscription.js"
SUB_PAGES = ROOT / "frontend 2" / "src" / "features" / "subscriptions" / "pages.js"


def text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_business_admin_has_subscription_tab_and_renderer():
    src = text(ADMIN_JS)
    assert '["subscription","Subscription"]' in src
    assert 'subscription:renderSubscription' in src
    assert 'function renderSubscription(panel)' in src


def test_subscription_tab_mounts_full_existing_subscription_manager():
    admin = text(ADMIN_JS)
    manager = text(SUB_JS)
    assert "SMESubscriptionManager" in admin
    assert "manager.mount(panel)" in admin
    for endpoint in ("/subscriptions/current", "/subscription-plans", "/subscriptions/payments", "/subscriptions"):
        assert endpoint in manager


def test_full_manager_supports_checkout_cancel_renew_and_resume():
    manager = text(SUB_JS)
    assert "/change-plan/checkout" in manager
    assert "/renew/checkout" in manager
    assert "/cancel" in manager
    assert "/resume" in manager
    assert "Secure Checkout" in manager


def test_subscription_has_one_canonical_location_in_business_admin():
    core = text(CORE_JS)
    routes = text(ROUTES)
    pages = text(SUB_PAGES)
    assert '["/subscription","subscription","◈","Subscription & Billing"]' not in core
    assert "'/subscription.html':'/subscription'" in routes
    assert "/business-admin?tab=subscription" in pages
