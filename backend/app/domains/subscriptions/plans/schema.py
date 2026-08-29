from datetime import datetime
from typing import Any
from pydantic import BaseModel, ConfigDict
class SubscriptionPlanRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    plan_id: int
    plan_name: str
    plan_description: str | None = None
    planfeatures: dict[str, Any] | None = None
    planpricing: dict[str, Any] | None = None
    created_at: datetime
