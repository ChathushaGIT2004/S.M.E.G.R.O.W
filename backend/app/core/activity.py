from typing import Any
from sqlalchemy.orm import Session
from app.models.activity_log import ActivityLog


def write_activity(
    db: Session,
    *,
    business_id: int,
    business_user_id: int | None,
    module_type: str,
    action_type: str,
    description: str,
    entity_id: int | None = None,
    entity_type: str | None = None,
    old_value: dict[str, Any] | None = None,
    new_value: dict[str, Any] | None = None,
    status: str = "SUCCESS",
    failure_reason: str | None = None,
    ip_address: str | None = None,
    device_info: dict | None = None,
) -> ActivityLog:
    log = ActivityLog(
        business_id=business_id,
        business_user_id=business_user_id,
        action_type=action_type,
        module_type=module_type,
        action_description=description,
        entity_id=entity_id,
        entity_type=entity_type or module_type,
        old_value=old_value,
        new_value=new_value,
        action_status=status,
        failure_reason=failure_reason,
        session_token=None,
        device_info=device_info,
        ip_address=ip_address,
    )
    db.add(log)
    db.flush()
    return log
