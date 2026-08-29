from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
PROJECT = BACKEND.parent


def test_hr_routes_are_business_scoped_for_admin_payroll():
    security = (BACKEND / "app/security/business_security.py").read_text(encoding="utf-8")
    resolver = (BACKEND / "app/security/permission_resolver.py").read_text(encoding="utf-8")
    assert '"hr"' in security
    assert '("hr", "GET", r"^/api/hr/payroll' in resolver


def test_business_admin_secondary_sections_do_not_blank_whole_page():
    js = (PROJECT / "frontend/public/legacy/js/business-admin.js").read_text(encoding="utf-8")
    assert "Promise.allSettled" in js
    assert 'api("/hr/payroll?limit=200")' in js
    assert "Other administration sections are still available" in js
