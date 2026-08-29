from sqlalchemy.orm import Session

from app.models.activity_log import ActivityLog
from app.models.auth_session import AuthSession


class SecurityActivity:

    def write(
        self,
        db: Session,
        *,
        action_type: str,
        action_status: str,
        session: AuthSession | None = None,
        user_id: int | None = None,
        business_user_id: int | None = None,
        description: str | None = None,
        failure_reason: str | None = None,
        ip_address: str | None = None,
        device_info: dict | None = None,
        new_value: dict | None = None,
    ) -> ActivityLog:

        log = ActivityLog(
            business_user_id=(
                business_user_id
                if business_user_id is not None
                else (
                    session.selected_business_user_id
                    if session is not None
                    else None
                )
            ),
            action_type=action_type,
            module_type="SECURITY",
            action_description=description,
            entity_id=(
                user_id
                if user_id is not None
                else (
                    session.user_id
                    if session is not None
                    else None
                )
            ),
            entity_type="USER",
            old_value=None,
            new_value=new_value,
            action_status=action_status,
            failure_reason=failure_reason,

            # token_hash only, never raw token.
            session_token=(
                session.token_hash
                if session is not None
                else None
            ),

            device_info=device_info,
            ip_address=ip_address,
        )

        db.add(log)
        db.flush()

        return log


security_activity = SecurityActivity()
