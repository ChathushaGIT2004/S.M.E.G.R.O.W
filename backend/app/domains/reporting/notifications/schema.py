from datetime import datetime
from pydantic import BaseModel, ConfigDict


class NotificationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    notification_id: int
    business_id: int
    business_user_id: int | None = None
    notification_type: str
    title: str
    message: str
    severity: str
    entity_type: str | None = None
    entity_id: int | None = None
    is_read: bool
    status: str
    created_at: datetime
    read_at: datetime | None = None
