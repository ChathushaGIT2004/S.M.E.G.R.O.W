from __future__ import annotations
import os
from fastapi import APIRouter, Depends, Header, HTTPException, Query
from fastapi.encoders import jsonable_encoder
from sqlalchemy.orm import Session
from app.core.session import get_db
from .service import MLDataService

router=APIRouter(prefix="/internal/ml-data", tags=["Internal ML Data"])
service=MLDataService()

def verify_key(x_ml_service_key: str | None = Header(default=None)):
    expected=os.getenv("SMEGROW_ML_SERVICE_KEY","dev-ml-key")
    if x_ml_service_key != expected:
        raise HTTPException(status_code=401, detail="Invalid ML service key")

def records(df):
    if df is None or df.empty: return []
    clean=df.where(df.notna(),None)
    return jsonable_encoder(clean.to_dict(orient="records"))

@router.get("/business/{business_id}", dependencies=[Depends(verify_key)])
def business(business_id:int, db:Session=Depends(get_db)):
    return {"success":True,"data":jsonable_encoder(service.get_business_profile(db,business_id)),"error":None}

@router.get("/sales/{business_id}", dependencies=[Depends(verify_key)])
def sales_business(business_id:int, days:int|None=Query(default=None), db:Session=Depends(get_db)):
    return {"success":True,"data":records(service.get_business_sales_lines(db,business_id,days)),"error":None}

@router.get("/sales", dependencies=[Depends(verify_key)])
def sales_all(days:int=240, db:Session=Depends(get_db)):
    return {"success":True,"data":records(service.get_all_recent_sales_lines(db,days)),"error":None}

@router.get("/subscription/{business_id}", dependencies=[Depends(verify_key)])
def subscription(business_id:int, db:Session=Depends(get_db)):
    return {"success":True,"data":jsonable_encoder(service.get_subscription(db,business_id)),"error":None}

@router.get("/inventory/{business_id}", dependencies=[Depends(verify_key)])
def inventory(business_id:int, db:Session=Depends(get_db)):
    return {"success":True,"data":records(service.get_inventory_items(db,business_id)),"error":None}

@router.get("/demand/{business_id}/{inventory_id}", dependencies=[Depends(verify_key)])
def demand(business_id:int, inventory_id:int, days:int|None=Query(default=None), db:Session=Depends(get_db)):
    return {"success":True,"data":records(service.get_product_daily_demand(db,business_id,inventory_id,days)),"error":None}

@router.get("/feedback/{business_id}", dependencies=[Depends(verify_key)])
def feedback(business_id:int, days:int|None=Query(default=None), db:Session=Depends(get_db)):
    return {"success":True,"data":records(service.get_feedbacks(db,business_id,days)),"error":None}


@router.get("/financial-events/{business_id}", dependencies=[Depends(verify_key)])
def financial_events(business_id:int, days:int=365, db:Session=Depends(get_db)):
    return {"success":True,"data":records(service.get_financial_events(db,business_id,days)),"error":None}

@router.get("/finance/{business_id}", dependencies=[Depends(verify_key)])
def finance(business_id:int, lookback_days:int=90, db:Session=Depends(get_db)):
    return {"success":True,"data":jsonable_encoder(service.get_business_financial_snapshot(db,business_id,lookback_days)),"error":None}

@router.get("/purchase-orders/{business_id}", dependencies=[Depends(verify_key)])
def purchase_orders(business_id:int, days:int=1095, db:Session=Depends(get_db)):
    return {"success":True,"data":records(service.get_purchase_orders(db,business_id,days)),"error":None}

@router.get("/stock-movements/{business_id}", dependencies=[Depends(verify_key)])
def stock_movements(business_id:int, days:int=365, db:Session=Depends(get_db)):
    return {"success":True,"data":records(service.get_stock_movements(db,business_id,days)),"error":None}

