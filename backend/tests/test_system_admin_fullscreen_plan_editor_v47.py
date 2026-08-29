from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parent


def app_text():
    return (PROJECT / "system-admin/src/App.jsx").read_text(encoding="utf-8")


def css_text():
    return (PROJECT / "system-admin/src/styles.css").read_text(encoding="utf-8")


def test_plan_editor_is_full_page_not_modal():
    app = app_text()
    assert "function PlanEditor({route})" in app
    assert "plan-editor-page" in app
    assert "#/plan-editor/new" in app
    assert "#/plan-editor/${p.plan_id}" in app
    assert "function PlanModal" not in app


def test_plan_editor_keeps_admin_shell_and_navigation():
    app = app_text()
    assert "admin-sidebar" in app
    assert "admin-topbar" in app
    assert "page.startsWith('plan-editor/')" in app
    assert "Back to subscriptions" in app


def test_subscription_features_are_contextual_to_plans():
    app = app_text()
    assert ">Plan features</button>" in app
    assert "kinds={['FEATURE','AI']}" in app
    assert "subscription_plans.planfeatures JSON" in app


def test_roles_and_permissions_are_contextual_to_security():
    app = app_text()
    assert ">Roles & profiles</button>" in app
    assert ">Permission tags</button>" in app
    assert "kinds={['ROLE_PROFILE','ROLE']}" in app
    assert "kinds={['PERMISSION']}" in app
    # No standalone configuration page in the main nav.
    nav_section = app.split("const NAV = [", 1)[1].split("]", 1)[0]
    assert "'configuration'" not in nav_section


def test_plan_editor_has_responsive_fullscreen_css():
    css = css_text()
    for token in [".plan-editor-page", ".plan-editor-grid", ".plan-editor-side", ".editor-sticky-actions"]:
        assert token in css
