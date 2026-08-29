from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models.subscription_plan import SubscriptionPlan
class SubscriptionPlanRepository:
    def get(self,db:Session,plan_id:int): return db.get(SubscriptionPlan,plan_id)
    def list(self,db:Session): return list(db.scalars(select(SubscriptionPlan).order_by(SubscriptionPlan.plan_id)).all())
repository=SubscriptionPlanRepository()
