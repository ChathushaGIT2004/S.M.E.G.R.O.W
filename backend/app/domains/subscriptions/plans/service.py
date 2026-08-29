from fastapi import HTTPException
from app.core.api_response import APIResponse
from .repository import repository
from .schema import SubscriptionPlanRead
class SubscriptionPlanService:
    def get(self,db,plan_id):
        e=repository.get(db,plan_id)
        if e is None: raise HTTPException(status_code=404,detail="Subscription plan not found.")
        return APIResponse(success=True,message="Subscription plan retrieved successfully.",data=SubscriptionPlanRead.model_validate(e),error=None)
    def list(self,db):
        rows = [x for x in repository.list(db) if (getattr(x, "planfeatures", None) or {}).get("is_active", True) is not False]
        return APIResponse(success=True,message="Subscription plans retrieved successfully.",data=[SubscriptionPlanRead.model_validate(x) for x in rows],error=None)
service=SubscriptionPlanService()
