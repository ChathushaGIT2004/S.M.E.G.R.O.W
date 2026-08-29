from sqlalchemy.orm import Session

from app.models.activity_log import ActivityLog
from app.models.auth_session import AuthSession
from app.models.business import Business
from app.models.business_user import BusinessUser


class BusinessActivityService:

    def created(
        self,
        db: Session,
        *,
        auth_session: AuthSession,
        business: Business,
        business_user: BusinessUser,
        ip_address: str | None = None,
        device_info: dict | None = None,
    ) -> ActivityLog:

        log = ActivityLog(
            business_user_id=
                business_user.business_user_id,
            action_type="BUSINESS_CREATED",
            module_type="BUSINESS",
            action_description=(
                "Business created and creator "
                "assigned as OWNER."
            ),
            entity_id=business.business_id,
            entity_type="BUSINESS",
            old_value=None,
            new_value={
                "business_id":
                    business.business_id,
                "name":
                    business.name,
                "created_by":
                    business_user.business_user_id,
                "user_id":
                    business_user.user_id,
                "role":
                    business_user.role,
            },
            action_status="SUCCESS",
            failure_reason=None,
            session_token=auth_session.token_hash,
            device_info=device_info,
            ip_address=ip_address,
        )

        db.add(log)
        db.flush()

        return log


business_activity_service = BusinessActivityService()
