from fastapi import APIRouter,Depends
from sqlalchemy.orm import Session
from app.core.api_response import APIResponse
from app.core.session import get_db
from app.domains.subscriptions.plans.schema import SubscriptionPlanRead
from app.domains.subscriptions.plans.service import service
router=APIRouter(prefix="/subscription-plans",tags=["Subscription Plans"])
@router.get("",response_model=APIResponse[list[SubscriptionPlanRead]])
def list_plans(db:Session=Depends(get_db)): return service.list(db)
@router.get("/{plan_id}",response_model=APIResponse[SubscriptionPlanRead])
def get_plan(plan_id:int,db:Session=Depends(get_db)): return service.get(db,plan_id)
