from datetime import datetime
from typing import Any
from pydantic import BaseModel, ConfigDict

class ActivityLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    log_id: int
    business_id: int | None = None
    business_user_id: int | None = None
    action_type: str
    module_type: str | None = None
    action_description: str | None = None
    entity_id: int | None = None
    entity_type: str | None = None
    old_value: dict[str, Any] | None = None
    new_value: dict[str, Any] | None = None
    action_status: str | None = None
    failure_reason: str | None = None
    device_info: dict[str, Any] | None = None
    ip_address: str | None = None
    created_at: datetime

class ActivityLogListRead(BaseModel):
    items: list[ActivityLogRead]
    total: int
    skip: int
    limit: int
