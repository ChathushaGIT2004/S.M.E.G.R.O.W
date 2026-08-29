from sqlalchemy.orm import Session

from app.models.activity_log import ActivityLog
from app.models.sales_document import SalesDocument


class SalesActivityService:

    def write(
        self,
        db: Session,
        *,
        business_user_id: int,
        document: SalesDocument,
        action_type: str,
        description: str,
        old_value: dict | None = None,
        new_value: dict | None = None,
        ip_address: str | None = None,
        device_info: dict | None = None,
    ) -> ActivityLog:

        log = ActivityLog(
            business_id=document.business_id,
            business_user_id=
                business_user_id,

            action_type=
                action_type,

            module_type=
                "SALES_DOCUMENT",

            action_description=
                description,

            entity_id=
                document.document_id,

            entity_type=
                "SALES_DOCUMENT",

            old_value=
                old_value,

            new_value=
                new_value,

            action_status=
                "SUCCESS",

            failure_reason=
                None,

            session_token=
                None,

            device_info=
                device_info,

            ip_address=
                ip_address,
        )

        db.add(log)
        db.flush()

        return log


sales_activity_service = SalesActivityService()
