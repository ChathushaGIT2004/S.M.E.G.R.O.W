from datetime import date
from fastapi import APIRouter,Depends,Query,Request
from sqlalchemy.orm import Session
from app.core.api_response import APIResponse
from app.core.session import get_db
from app.core.business_context import business_context
from app.domains.intelligence.analytics.schema import AnalyticsDashboardRead,CustomerPerformanceRead,InventoryPerformanceRead,ProductCombinationRead,ProductPerformanceRead,TrendRead,ModuleMetricsRead
from app.domains.intelligence.analytics.service import service
router=APIRouter(prefix="/analytics",tags=["Business Analytics"])
def bid(r): return business_context(r)[0]
@router.get("/dashboard",response_model=APIResponse[AnalyticsDashboardRead])
def dashboard(request:Request,from_date:date|None=None,to_date:date|None=None,db:Session=Depends(get_db)): return service.dashboard(db,business_id=bid(request),from_date=from_date,to_date=to_date)
@router.get("/sales-summary",response_model=APIResponse[AnalyticsDashboardRead])
def sales_summary(request:Request,from_date:date|None=None,to_date:date|None=None,db:Session=Depends(get_db)): return service.dashboard(db,business_id=bid(request),from_date=from_date,to_date=to_date)
@router.get("/overview",response_model=APIResponse[AnalyticsDashboardRead])
def overview(request:Request,from_date:date|None=None,to_date:date|None=None,db:Session=Depends(get_db)): return service.dashboard(db,business_id=bid(request),from_date=from_date,to_date=to_date)
@router.get("/top-products",response_model=APIResponse[ProductPerformanceRead])
def top_products(request:Request,from_date:date|None=None,to_date:date|None=None,sort_by:str=Query("quantity",pattern="^(quantity|revenue|profit|margin|orders)$"),limit:int=Query(10,ge=1,le=100),db:Session=Depends(get_db)): return service.top_products(db,business_id=bid(request),from_date=from_date,to_date=to_date,sort_by=sort_by,limit=limit)
@router.get("/best-products",response_model=APIResponse[ProductPerformanceRead])
def best_products(request:Request,from_date:date|None=None,to_date:date|None=None,limit:int=Query(10,ge=1,le=100),db:Session=Depends(get_db)): return service.best_products(db,business_id=bid(request),from_date=from_date,to_date=to_date,limit=limit)
@router.get("/most-profitable-products",response_model=APIResponse[ProductPerformanceRead])
def profitable(request:Request,from_date:date|None=None,to_date:date|None=None,limit:int=Query(10,ge=1,le=100),db:Session=Depends(get_db)): return service.profitable_products(db,business_id=bid(request),from_date=from_date,to_date=to_date,limit=limit)
@router.get("/product-performance",response_model=APIResponse[ProductPerformanceRead])
def product_performance(request:Request,from_date:date|None=None,to_date:date|None=None,sort_by:str="gross_profit",limit:int=Query(100,ge=1,le=500),db:Session=Depends(get_db)): return service.product_performance(db,business_id=bid(request),from_date=from_date,to_date=to_date,sort_by=sort_by,limit=limit)
@router.get("/product-combinations",response_model=APIResponse[ProductCombinationRead])
def product_combinations(request:Request,from_date:date|None=None,to_date:date|None=None,limit:int=Query(10,ge=1,le=100),db:Session=Depends(get_db)): return service.combinations(db,business_id=bid(request),from_date=from_date,to_date=to_date,limit=limit)
@router.get("/sales-trend",response_model=APIResponse[TrendRead])
def sales_trend(request:Request,from_date:date|None=None,to_date:date|None=None,group_by:str=Query("month",pattern="^(day|week|month)$"),db:Session=Depends(get_db)): return service.trend(db,business_id=bid(request),from_date=from_date,to_date=to_date,group_by=group_by)
@router.get("/profit-trend",response_model=APIResponse[TrendRead])
def profit_trend(request:Request,from_date:date|None=None,to_date:date|None=None,group_by:str=Query("month",pattern="^(day|week|month)$"),db:Session=Depends(get_db)): return service.trend(db,business_id=bid(request),from_date=from_date,to_date=to_date,group_by=group_by)
@router.get("/customer-performance",response_model=APIResponse[CustomerPerformanceRead])
def customer_performance(request:Request,from_date:date|None=None,to_date:date|None=None,limit:int=Query(20,ge=1,le=100),db:Session=Depends(get_db)): return service.customers(db,business_id=bid(request),from_date=from_date,to_date=to_date,limit=limit)
@router.get("/inventory-performance",response_model=APIResponse[InventoryPerformanceRead])
def inventory_performance(request:Request,from_date:date|None=None,to_date:date|None=None,db:Session=Depends(get_db)): return service.inventory(db,business_id=bid(request),from_date=from_date,to_date=to_date)

@router.get("/module-metrics/{domain}",response_model=APIResponse[ModuleMetricsRead])
def module_metrics(domain:str,request:Request,as_of:date|None=None,db:Session=Depends(get_db)):
    try:
        return service.module_metrics(db,business_id=bid(request),domain=domain,as_of=as_of)
    except ValueError as exc:
        from fastapi import HTTPException
        raise HTTPException(status_code=404,detail=str(exc)) from exc
