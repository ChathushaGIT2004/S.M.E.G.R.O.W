from fastapi import HTTPException

from app.security.context import SecurityContext
from app.security.feature import SecurityFeature
from app.security.repository import repository
from app.security.session_security import session_security


class BusinessSecurity(SecurityFeature):

    def __init__(self):
        super().__init__(
            "business",
            True,
        )

        self.business_modules = {
            "business",
            "business-users",
            "business-admin",
            "my-account",
            "hr",
            "inventories",
            "suppliers",
            "stock-movements",
            "customers",
            "sales-documents",
            "feedbacks",
            "payrolls",
            "expenses",
            "financial-transactions",
            "assets",
            "taxes",
            "tax-payment-records",
            "tax-engine",
            "subscriptions",
            "activity-logs",
            "employee-requests",
            "ai-insights",
            "ai-forecasting",
            "analytics",
            "accounting",
            "capital",
            "loans",
            "crm",
            "notifications",
            "reports",
            "backups",
        }


    def add_module(
        self,
        module: str,
    ) -> None:
        self.business_modules.add(module)


    def remove_module(
        self,
        module: str,
    ) -> None:
        self.business_modules.discard(module)


    def should_check(
        self,
        context: SecurityContext,
    ) -> bool:

        if context.is_public:
            return False

        # Special endpoint:
        # POST /api/business is allowed with:
        # TEMPORARY + CREATE_BUSINESS
        # OR a normal BUSINESS session.
        if (
            context.method == "POST"
            and context.path == "/api/business"
        ):
            return True

        return (
            context.module
            in self.business_modules
        )


    def check(
        self,
        context: SecurityContext,
    ) -> None:

        session = context.session

        if session is None:
            raise HTTPException(
                status_code=401,
                detail="Valid session required.",
            )

        # ========================================================
        # FIRST BUSINESS CREATION
        # ========================================================

        if (
            context.method == "POST"
            and context.path == "/api/business"
            and session.session_type == "TEMPORARY"
        ):
            session_security.require_business_creation_session(
                session
            )

            # A temporary identity session has no selected BusinessUser.
            # Skip business-role permission checks only for this create action.
            context.metadata[
                "temporary_business_creation"
            ] = True

            return

        # ========================================================
        # NORMAL BUSINESS-SCOPED ACCESS
        # ========================================================

        session_security.require_business_session(
            session
        )

        business_user = (
            repository.get_business_user(
                context.db,
                session.selected_business_user_id,
            )
        )

        if business_user is None:
            raise HTTPException(
                status_code=403,
                detail="Business access not found.",
            )

        if business_user.user_id != session.user_id:
            raise HTTPException(
                status_code=403,
                detail=(
                    "Business access does not belong "
                    "to this session user."
                ),
            )

        if str(business_user.status).upper() != "ACTIVE":
            raise HTTPException(
                status_code=403,
                detail="Business access is inactive.",
            )

        context.business_user = business_user


business_security = BusinessSecurity()
