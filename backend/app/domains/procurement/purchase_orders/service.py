from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.models.purchase_order import SupplierPurchaseOrder, SupplierPurchaseOrderLine
from app.models.stock_movement import StockMovement
from app.core.activity import write_activity
from .repository import repository
from .schema import (
    PurchaseOrderCreate,
    PurchaseOrderLineRead,
    PurchaseOrderListRead,
    PurchaseOrderRead,
    PurchaseOrderReceive,
    PurchaseOrderUpdate,
)


class PurchaseOrderService:
    def _read(self, db: Session, entity: SupplierPurchaseOrder) -> PurchaseOrderRead:
        lines = repository.lines(db, purchase_order_id=entity.purchase_order_id)
        return PurchaseOrderRead(
            purchase_order_id=entity.purchase_order_id,
            business_id=entity.business_id,
            supplier_id=entity.supplier_id,
            order_date=entity.order_date,
            expected_delivery_date=entity.expected_delivery_date,
            actual_delivery_date=entity.actual_delivery_date,
            status=entity.status,
            total_amount=entity.total_amount,
            notes=entity.notes,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            created_by=entity.created_by,
            updated_by=entity.updated_by,
            lines=[PurchaseOrderLineRead.model_validate(x) for x in lines],
        )

    def _get(self, db: Session, *, purchase_order_id: int, business_id: int) -> SupplierPurchaseOrder:
        entity = repository.get(db, purchase_order_id=purchase_order_id, business_id=business_id)
        if entity is None:
            raise HTTPException(status_code=404, detail="Purchase order not found.")
        return entity

    def create(self, db: Session, *, payload: PurchaseOrderCreate, business_id: int, business_user_id: int, ip_address=None, device_info=None) -> APIResponse:
        if repository.supplier(db, supplier_id=payload.supplier_id, business_id=business_id) is None:
            raise HTTPException(status_code=400, detail="Supplier does not belong to the active business.")
        inventory_rows = {}
        for line in payload.lines:
            inv = repository.inventory(db, inventory_id=line.inventory_id, business_id=business_id)
            if inv is None:
                raise HTTPException(status_code=400, detail=f"Inventory {line.inventory_id} does not belong to the active business.")
            inventory_rows[line.inventory_id] = inv

        total = sum(Decimal(str(x.unit_cost)) * x.ordered_quantity for x in payload.lines)
        entity = SupplierPurchaseOrder(
            business_id=business_id,
            supplier_id=payload.supplier_id,
            order_date=payload.order_date,
            expected_delivery_date=payload.expected_delivery_date,
            status="ORDERED",
            total_amount=total,
            notes=payload.notes,
            created_by=business_user_id,
            updated_by=business_user_id,
        )
        db.add(entity); db.flush()
        for line in payload.lines:
            db.add(SupplierPurchaseOrderLine(
                purchase_order_id=entity.purchase_order_id,
                inventory_id=line.inventory_id,
                ordered_quantity=line.ordered_quantity,
                received_quantity=0,
                unit_cost=line.unit_cost,
            ))
        db.flush()
        write_activity(db, business_id=business_id, business_user_id=business_user_id,
            module_type="PURCHASE_ORDER", action_type="PURCHASE_ORDER_CREATE",
            description="Supplier purchase order created.", entity_id=entity.purchase_order_id,
            new_value={"supplier_id": entity.supplier_id, "total_amount": float(total), "line_count": len(payload.lines)},
            ip_address=ip_address, device_info=device_info)
        db.commit(); db.refresh(entity)
        return APIResponse(success=True, message="Purchase order created successfully.", data=self._read(db, entity), error=None)

    def get(self, db: Session, *, purchase_order_id: int, business_id: int) -> APIResponse:
        return APIResponse(success=True, message="Purchase order retrieved successfully.", data=self._read(db, self._get(db, purchase_order_id=purchase_order_id, business_id=business_id)), error=None)

    def list(self, db: Session, *, business_id: int, skip: int, limit: int, supplier_id: int | None, status: str | None) -> APIResponse:
        items = repository.list(db, business_id=business_id, skip=skip, limit=limit, supplier_id=supplier_id, status=status)
        return APIResponse(success=True, message="Purchase orders retrieved successfully.", data=PurchaseOrderListRead(
            items=[self._read(db, x) for x in items],
            total=repository.count(db, business_id=business_id, supplier_id=supplier_id, status=status),
            skip=skip, limit=limit,
        ), error=None)

    def update(self, db: Session, *, purchase_order_id: int, payload: PurchaseOrderUpdate, business_id: int, business_user_id: int, ip_address=None, device_info=None) -> APIResponse:
        entity = self._get(db, purchase_order_id=purchase_order_id, business_id=business_id)
        if entity.status in {"RECEIVED", "CANCELLED"}:
            raise HTTPException(status_code=400, detail="Received or cancelled purchase orders cannot be edited.")
        data = payload.model_dump(exclude_unset=True)
        if data.get("expected_delivery_date") and data["expected_delivery_date"] < entity.order_date:
            raise HTTPException(status_code=400, detail="expected_delivery_date cannot be before order_date.")
        for field, value in data.items():
            setattr(entity, field, value.upper() if field == "status" and value else value)
        entity.updated_by = business_user_id
        write_activity(db, business_id=business_id, business_user_id=business_user_id,
            module_type="PURCHASE_ORDER", action_type="PURCHASE_ORDER_UPDATE", description="Purchase order updated.",
            entity_id=entity.purchase_order_id, new_value=data, ip_address=ip_address, device_info=device_info)
        db.commit(); db.refresh(entity)
        return APIResponse(success=True, message="Purchase order updated successfully.", data=self._read(db, entity), error=None)

    def receive(self, db: Session, *, purchase_order_id: int, payload: PurchaseOrderReceive, business_id: int, business_user_id: int, ip_address=None, device_info=None) -> APIResponse:
        entity = self._get(db, purchase_order_id=purchase_order_id, business_id=business_id)
        if entity.status == "CANCELLED":
            raise HTTPException(status_code=400, detail="Cancelled purchase orders cannot be received.")
        if payload.actual_delivery_date < entity.order_date:
            raise HTTPException(status_code=400, detail="actual_delivery_date cannot be before order_date.")

        lines = repository.lines(db, purchase_order_id=entity.purchase_order_id)
        requested = {x.line_id: x.received_quantity for x in (payload.lines or [])}
        line_ids = {x.line_id for x in lines}
        unknown = set(requested) - line_ids
        if unknown:
            raise HTTPException(status_code=400, detail=f"Unknown purchase-order line(s): {sorted(unknown)}")

        received_any = False
        complete = True
        for line in lines:
            new_received = requested.get(line.line_id, line.ordered_quantity if payload.mark_complete else line.received_quantity)
            if new_received < line.received_quantity:
                raise HTTPException(status_code=400, detail="received_quantity cannot be reduced.")
            if new_received > line.ordered_quantity:
                raise HTTPException(status_code=400, detail="received_quantity cannot exceed ordered_quantity.")
            delta = int(new_received - line.received_quantity)
            if delta > 0:
                inv = repository.inventory(db, inventory_id=line.inventory_id, business_id=business_id, lock=True)
                if inv is None:
                    raise HTTPException(status_code=400, detail=f"Inventory {line.inventory_id} is no longer available.")
                before = int(inv.current_stock or 0)
                after = before + delta
                inv.current_stock = after
                inv.updated_by = business_user_id
                db.add(StockMovement(
                    inventory_id=inv.inventory_id,
                    movement_type="IN",
                    source_type="PURCHASE_ORDER",
                    stock_amount=delta,
                    available_stock=after,
                    unit_cost=line.unit_cost,
                    selling_price=(((inv.price or {}).get("current") or {}).get("selling_price")),
                    reference_type="PURCHASE_ORDER",
                    reference_id=entity.purchase_order_id,
                    movement_date=payload.actual_delivery_date,
                    supplier_id=entity.supplier_id,
                    remarks=f"Received from supplier purchase order #{entity.purchase_order_id}",
                    created_by=business_user_id,
                    updated_by=business_user_id,
                ))
                line.received_quantity = new_received
                received_any = True
            if int(line.received_quantity or 0) < int(line.ordered_quantity or 0):
                complete = False

        # Recalculate after updates in the current unit of work.
        complete = all(int(x.received_quantity or 0) >= int(x.ordered_quantity or 0) for x in lines)
        if complete and payload.mark_complete:
            entity.status = "RECEIVED"
            entity.actual_delivery_date = payload.actual_delivery_date
        else:
            entity.status = "PARTIALLY_RECEIVED"
        entity.updated_by = business_user_id
        write_activity(db, business_id=business_id, business_user_id=business_user_id,
            module_type="PURCHASE_ORDER", action_type="PURCHASE_ORDER_RECEIVE",
            description="Purchase order stock receipt recorded.", entity_id=entity.purchase_order_id,
            new_value={"status": entity.status, "actual_delivery_date": str(entity.actual_delivery_date) if entity.actual_delivery_date else None},
            ip_address=ip_address, device_info=device_info)
        db.commit(); db.refresh(entity)
        return APIResponse(success=True, message=("Purchase order received successfully." if complete else "Partial purchase-order receipt recorded."), data=self._read(db, entity), error=None)


service = PurchaseOrderService()
