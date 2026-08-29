from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session
from app.core.api_response import APIResponse
from app.core.session import get_db
from app.core.business_context import business_context, request_meta
from app.domains.inventory.stock.schema import PriceCalculatorRead, PriceCalculatorRequest, StockMovementCreate, StockMovementListRead, StockMovementRead
from app.domains.inventory.stock.service import service

router = APIRouter(prefix="/stock-movements", tags=["Stock Movements"])

@router.post("/price-calculator", response_model=APIResponse[PriceCalculatorRead])
def calculate_stock_price(payload: PriceCalculatorRequest, request: Request, db: Session = Depends(get_db)):
    business_id, _, _ = business_context(request)
    return service.calculate_price(db, payload=payload, business_id=business_id)


@router.post("", response_model=APIResponse[StockMovementRead])
def create_stock_movement(payload: StockMovementCreate, request: Request, db: Session = Depends(get_db)):
    business_id, business_user_id, _ = business_context(request); ip, device = request_meta(request)
    return service.create(db, payload=payload, business_id=business_id, business_user_id=business_user_id, ip_address=ip, device_info=device)

@router.get("", response_model=APIResponse[StockMovementListRead])
def list_stock_movements(request: Request, skip: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=500), inventory_id: int | None = None, movement_type: str | None = None, db: Session = Depends(get_db)):
    business_id, _, _ = business_context(request)
    return service.list(db, business_id=business_id, skip=skip, limit=limit, inventory_id=inventory_id, movement_type=movement_type)

@router.get("/inventory/{inventory_id}", response_model=APIResponse[StockMovementListRead])
def inventory_stock_history(inventory_id: int, request: Request, skip: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=500), db: Session = Depends(get_db)):
    business_id, _, _ = business_context(request)
    return service.list(db, business_id=business_id, skip=skip, limit=limit, inventory_id=inventory_id, movement_type=None)

@router.get("/{movement_id}", response_model=APIResponse[StockMovementRead])
def get_stock_movement(movement_id: int, request: Request, db: Session = Depends(get_db)):
    business_id, _, _ = business_context(request)
    return service.get(db, movement_id=movement_id, business_id=business_id)
