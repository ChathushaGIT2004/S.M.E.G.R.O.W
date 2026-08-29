from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APP = (ROOT / 'system-admin' / 'src' / 'App.jsx').read_text(encoding='utf-8')
CSS = (ROOT / 'system-admin' / 'src' / 'styles.css').read_text(encoding='utf-8')


def test_admin_shell_has_working_mobile_drawer():
    assert "const [menuOpen,setMenuOpen]=useState(false)" in APP
    assert 'admin-menu-btn' in APP
    assert 'admin-nav-backdrop' in APP
    assert "setMenuOpen(false)" in APP
    assert "admin-sidebar ${menuOpen?'open':''}" in APP


def test_sidebar_and_main_have_independent_scroll_layout():
    assert 'grid-template-rows:auto minmax(0,1fr) auto' in CSS
    assert '.admin-nav{' in CSS and 'overflow-y:auto' in CSS
    assert '.admin-main{' in CSS and 'overflow-y:auto' in CSS
    assert 'body.system-admin-body{height:100dvh;overflow:hidden;}' in CSS
    assert '.admin-topbar{' in CSS and 'position:sticky' in CSS


def test_configuration_tag_and_plan_editor_features_remain_present():
    assert 'CatalogManager' in APP
    assert '/system-admin/configuration/catalog' in APP
    assert 'ROLE_PROFILE' in APP
    assert 'PERMISSION' in APP
    assert 'PlanEditor' in APP
    assert 'subscription_plans.planfeatures JSON' in APP
