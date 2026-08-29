from sqlalchemy.orm import Session
from app.models.activity_log import ActivityLog


def write_admin_audit(
    db: Session,
    *,
    admin_user_id: int,
    action: str,
    description: str,
    entity_type: str | None = None,
    entity_id: int | None = None,
    old_value: dict | None = None,
    new_value: dict | None = None,
    status: str = "SUCCESS",
    failure_reason: str | None = None,
    ip_address: str | None = None,
):
    payload = dict(new_value or {})
    payload["system_admin_user_id"] = admin_user_id
    row = ActivityLog(
        business_id=None,
        business_user_id=None,
        action_type=f"SYSTEM_ADMIN_{action}",
        module_type="SYSTEM_ADMIN",
        action_description=description,
        entity_id=entity_id,
        entity_type=entity_type,
        old_value=old_value,
        new_value=payload,
        action_status=status,
        failure_reason=failure_reason,
        ip_address=ip_address,
    )
    db.add(row)
    db.flush()
    return row
