from app.security.business_security import business_security
from app.security.permission_resolver import permission_resolver


def test_business_admin_is_business_scoped_module():
    assert "business-admin" in business_security.business_modules


def test_business_admin_get_requires_read_permission():
    permission = permission_resolver.resolve(
        "business-admin",
        "GET",
        "/api/business-admin/summary",
    )
    assert permission == "BUSINESS_ADMIN_READ"


def test_business_admin_patch_requires_update_permission():
    permission = permission_resolver.resolve(
        "business-admin",
        "PATCH",
        "/api/business-admin/members/10",
    )
    assert permission == "BUSINESS_ADMIN_UPDATE"
