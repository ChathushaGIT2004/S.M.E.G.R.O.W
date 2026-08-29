from sqlalchemy.orm import Session

from app.models.activity_log import ActivityLog


class AuthenticationActivityService:

    def write(
        self,
        db: Session,
        *,
        action_type: str,
        action_status: str,
        user_id: int | None = None,
        description: str | None = None,
        failure_reason: str | None = None,
        session_reference: str | None = None,
        ip_address: str | None = None,
        device_info: dict | None = None,
        new_value: dict | None = None,
    ) -> ActivityLog:

        log = ActivityLog(
            business_user_id=None,
            action_type=action_type,
            module_type="AUTHENTICATION",
            action_description=description,
            entity_id=user_id,
            entity_type="USER",
            old_value=None,
            new_value=new_value,
            action_status=action_status,
            failure_reason=failure_reason,

            # Only a hash/reference may be stored here.
            session_token=session_reference,

            device_info=device_info,
            ip_address=ip_address,
        )

        db.add(log)
        db.flush()

        return log


authentication_activity_service = AuthenticationActivityService()
