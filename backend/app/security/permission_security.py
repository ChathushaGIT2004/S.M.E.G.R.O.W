from fastapi import HTTPException

from app.security.context import SecurityContext
from app.security.feature import SecurityFeature
from app.security.permission_map import ROLE_PERMISSIONS
from app.security.permission_resolver import permission_resolver
from app.domains.hr.permissions import resolve_member_permissions


class PermissionSecurity(SecurityFeature):
    def __init__(self):
        super().__init__("permission", True)

    def should_check(self, context: SecurityContext) -> bool:
        return not context.is_public and context.business_user is not None

    def check(self, context: SecurityContext) -> None:
        permission = permission_resolver.resolve(context.module, context.method, context.path)
        if permission is None:
            return
        context.permission = permission

        membership = context.business_user
        role = str(membership.role).upper()

        # OWNER remains full-access. PARTNER/EMPLOYEE permissions now come from
        # the membership profile + explicit overrides stored on BusinessUser.
        if role in {"PARTNER", "EMPLOYEE"}:
            allowed = resolve_member_permissions(
                role,
                getattr(membership, "permission_profile", None),
                getattr(membership, "permission_overrides", None),
            )
        else:
            allowed = ROLE_PERMISSIONS.get(role, set())

        if "*" in allowed or permission in allowed:
            return
        raise HTTPException(status_code=403, detail=f"Permission '{permission}' is required.")


permission_security = PermissionSecurity()
