from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.core.session import get_db
from .auth_router import router as auth_router
from .schema import AccountActionRequest, BusinessStatusUpdate, CandidateReview, PlanCreate, PlanUpdate, TaxCreate, TaxRateCreate, CatalogTagCreate, CatalogTagUpdate
from .security import require_system_admin
from .service import service

router=APIRouter(prefix="/system-admin",tags=["System Administrator"])
router.include_router(auth_router)


def protected(request:Request,db:Session):
    require_system_admin(request,db)


def ok(message,data): return APIResponse(success=True,message=message,data=data,error=None)

@router.get("/dashboard")
def dashboard(request:Request,db:Session=Depends(get_db)):
    protected(request,db); return ok("Platform overview retrieved.",service.dashboard(db))

@router.get("/businesses")
def businesses(request:Request,q:str|None=None,status:str|None=None,db:Session=Depends(get_db)):
    protected(request,db); return ok("Businesses retrieved.",service.businesses(db,q,status))

@router.patch("/businesses/{business_id}/status")
def business_status(business_id:int,payload:BusinessStatusUpdate,request:Request,db:Session=Depends(get_db)):
    protected(request,db); return ok("Business status updated.",service.update_business_status(db,request,business_id,payload))

@router.get("/accounts")
def accounts(request:Request,q:str|None=None,status:str|None=None,db:Session=Depends(get_db)):
    protected(request,db); return ok("Privacy-limited accounts retrieved.",service.accounts(db,q,status))

@router.post("/accounts/{user_id}/{action}")
def account_action(user_id:int,action:str,payload:AccountActionRequest,request:Request,db:Session=Depends(get_db)):
    protected(request,db); return ok("Account action completed.",service.account_action(db,request,user_id,action,payload))

@router.get("/subscription-plans")
def plans(request:Request,db:Session=Depends(get_db)):
    protected(request,db); return ok("Subscription plans retrieved.",service.plans(db))

@router.post("/subscription-plans")
def create_plan(payload:PlanCreate,request:Request,db:Session=Depends(get_db)):
    protected(request,db); return ok("Subscription plan created.",service.create_plan(db,request,payload))

@router.patch("/subscription-plans/{plan_id}")
def update_plan(plan_id:int,payload:PlanUpdate,request:Request,db:Session=Depends(get_db)):
    protected(request,db); return ok("Subscription plan updated.",service.update_plan(db,request,plan_id,payload))

@router.get("/subscriptions")
def subscriptions(request:Request,db:Session=Depends(get_db)):
    protected(request,db); return ok("Subscriptions retrieved.",service.subscriptions(db))

@router.post("/subscriptions/{subscription_id}/cancel")
def cancel_subscription(subscription_id:int,payload:AccountActionRequest,request:Request,db:Session=Depends(get_db)):
    protected(request,db); return ok("Subscription cancelled.",service.cancel_subscription(db,request,subscription_id,payload.reason))

@router.get("/billing")
def billing(request:Request,db:Session=Depends(get_db)):
    protected(request,db); return ok("Subscription billing history retrieved.",service.billing(db))

@router.get("/configuration/catalog")
def configuration_catalog(request:Request,db:Session=Depends(get_db)):
    protected(request,db); return ok("Platform configuration catalog retrieved.",service.configuration_catalog(db))

@router.post("/configuration/tags/{kind}")
def create_configuration_tag(kind:str,payload:CatalogTagCreate,request:Request,db:Session=Depends(get_db)):
    protected(request,db); return ok("Platform tag created.",service.create_catalog_tag(db,request,kind,payload))

@router.patch("/configuration/tags/{kind}/{key}")
def update_configuration_tag(kind:str,key:str,payload:CatalogTagUpdate,request:Request,db:Session=Depends(get_db)):
    protected(request,db); return ok("Platform tag updated.",service.update_catalog_tag(db,request,kind,key,payload))

@router.delete("/configuration/tags/{kind}/{key}")
def delete_configuration_tag(kind:str,key:str,request:Request,db:Session=Depends(get_db)):
    protected(request,db); return ok("Platform tag deleted.",service.delete_catalog_tag(db,request,kind,key))

@router.get("/taxes")
def taxes(request:Request,db:Session=Depends(get_db)):
    protected(request,db); return ok("Tax definitions retrieved.",service.taxes(db))

@router.post("/taxes")
def create_tax(payload:TaxCreate,request:Request,db:Session=Depends(get_db)):
    protected(request,db); return ok("Tax definition created.",service.create_tax(db,request,payload))

@router.post("/taxes/{tax_id}/rates")
def add_tax_rate(tax_id:int,payload:TaxRateCreate,request:Request,db:Session=Depends(get_db)):
    protected(request,db); return ok("Tax rate version published.",service.add_tax_rate(db,request,tax_id,payload))

@router.get("/tax-update-candidates")
def tax_candidates(request:Request,db:Session=Depends(get_db)):
    protected(request,db); return ok("Tax update candidates retrieved.",service.tax_candidates(db))

@router.patch("/tax-update-candidates/{candidate_id}")
def review_candidate(candidate_id:int,payload:CandidateReview,request:Request,db:Session=Depends(get_db)):
    protected(request,db); return ok("Tax update candidate reviewed.",service.review_candidate(db,request,candidate_id,payload))

@router.get("/security/sessions")
def security_sessions(request:Request,db:Session=Depends(get_db)):
    protected(request,db); return ok("Security sessions retrieved.",service.security_sessions(db))

@router.get("/security/events")
def security_events(request:Request,db:Session=Depends(get_db)):
    protected(request,db); return ok("Security events retrieved.",service.security_events(db))

@router.get("/audit")
def audit(request:Request,db:Session=Depends(get_db)):
    protected(request,db); return ok("System administrator audit retrieved.",service.audit(db))

@router.get("/ai-runs")
def ai_runs(request:Request,db:Session=Depends(get_db)):
    protected(request,db); return ok("AI/ML operational runs retrieved.",service.ai_runs(db))

@router.get("/ml/models")
def ml_models(request:Request,db:Session=Depends(get_db)):
    protected(request,db); return ok("ML model registry retrieved.",service.ml_models(db))

@router.get("/ml/models/{model_id}")
def ml_model(model_id:str,request:Request,db:Session=Depends(get_db)):
    protected(request,db); return ok("ML model details retrieved.",service.ml_model(db,model_id))

