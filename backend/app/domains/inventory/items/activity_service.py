from sqlalchemy.orm import Session

from app.models.activity_log import ActivityLog
from app.models.inventory import Inventory


class InventoryActivityService:

    def write(
        self,
        db: Session,
        *,
        business_user_id: int,
        inventory: Inventory,
        action_type: str,
        description: str,
        old_value: dict | None = None,
        new_value: dict | None = None,
        ip_address: str | None = None,
        device_info: dict | None = None,
    ) -> ActivityLog:

        log = ActivityLog(
            business_user_id=business_user_id,
            action_type=action_type,
            module_type="INVENTORY",
            action_description=description,
            entity_id=inventory.inventory_id,
            entity_type="INVENTORY",
            old_value=old_value,
            new_value=new_value,
            action_status="SUCCESS",
            failure_reason=None,
            session_token=None,
            device_info=device_info,
            ip_address=ip_address,
        )

        db.add(log)
        db.flush()

        return log


inventory_activity_service = InventoryActivityService()
