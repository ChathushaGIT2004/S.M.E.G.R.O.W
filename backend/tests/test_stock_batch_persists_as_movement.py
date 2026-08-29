from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from pathlib import Path

import pytest

from app.models.stock_movement import StockMovement
from app.domains.inventory.stock.schema import StockCostBreakdown, StockMovementCreate
from app.domains.inventory.stock.service import StockMovementService
import app.domains.inventory.stock.service as stock_service_module


class FakeDB:
    def __init__(self):
        self.added = []

    def add(self, entity):
        self.added.append(entity)

    def flush(self):
        now = datetime.now(timezone.utc)
        for entity in self.added:
            if isinstance(entity, StockMovement):
                entity.movement_id = entity.movement_id or 901
                entity.created_at = entity.created_at or now
                entity.updated_at = entity.updated_at or now

    def commit(self):
        pass

    def refresh(self, entity):
        if isinstance(entity, StockMovement):
            now = datetime.now(timezone.utc)
            entity.movement_id = entity.movement_id or 901
            entity.created_at = entity.created_at or now
            entity.updated_at = entity.updated_at or now


def test_manual_stock_batch_is_persisted_as_stock_movement(monkeypatch):
    inventory = SimpleNamespace(
        inventory_id=11,
        business_id=7,
        current_stock=20,
        price={"current": {"selling_price": 1400, "cost_price": 900, "currency": "LKR"}},
        updated_by=None,
    )

    monkeypatch.setattr(stock_service_module.repository, "get_inventory", lambda *a, **k: inventory)
    monkeypatch.setattr(stock_service_module, "write_activity", lambda *a, **k: None)

    db = FakeDB()
    payload = StockMovementCreate(
        inventory_id=11,
        movement_type="IN",
        source_type="STOCK_BATCH",
        stock_amount=10,
        selling_price=Decimal("1500.00"),
        cost_breakdown=StockCostBreakdown(
            purchase_or_material_cost=9000,
            utilities_cost=500,
            transport_cost=500,
        ),
        desired_gross_margin_percent=Decimal("25"),
        remarks="August batch",
    )

    response = StockMovementService().create(
        db,
        payload=payload,
        business_id=7,
        business_user_id=99,
    )

    movement = next(x for x in db.added if isinstance(x, StockMovement))
    assert movement.__tablename__ == "stock_movements"
    assert movement.movement_type == "IN"
    assert movement.source_type == "STOCK_BATCH"
    assert movement.inventory_id == 11
    assert movement.stock_amount == 10
    assert movement.available_stock == 30
    assert movement.unit_cost == Decimal("1000.00")
    assert movement.selling_price == Decimal("1500.00")
    assert movement.total_batch_cost == Decimal("10000.00")
    assert movement.cost_breakdown["utilities_cost"] == 500.0
    assert movement.pricing_snapshot["storage"] == "stock_movements"
    assert movement.pricing_snapshot["source_type"] == "STOCK_BATCH"
    assert inventory.current_stock == 30
    assert response.data.movement_id == 901


def test_stock_batch_requires_cost_and_selling_price(monkeypatch):
    inventory = SimpleNamespace(
        inventory_id=11,
        business_id=7,
        current_stock=20,
        price={"current": {}},
        updated_by=None,
    )
    monkeypatch.setattr(stock_service_module.repository, "get_inventory", lambda *a, **k: inventory)
    monkeypatch.setattr(stock_service_module, "write_activity", lambda *a, **k: None)

    with pytest.raises(Exception) as exc:
        StockMovementService().create(
            FakeDB(),
            payload=StockMovementCreate(
                inventory_id=11,
                movement_type="IN",
                source_type="STOCK_BATCH",
                stock_amount=10,
            ),
            business_id=7,
            business_user_id=99,
        )
    assert "detailed cost breakdown" in str(exc.value)


def test_frontend_save_batch_calls_existing_stock_movement_route_only():
    root = Path(__file__).resolve().parents[2]
    pages = (root / "frontend" / "public" / "legacy" / "js" / "pages.js").read_text(encoding="utf-8")
    assert 'id="saveStockMovementBatch"' in pages
    assert 'source_type:"STOCK_BATCH"' in pages
    assert 'savedMovement=await api("/stock-movements"' in pages
    assert 'if(!savedMovement?.movement_id)' in pages
    assert 'Saving to Stock Movements…' in pages
    assert '/stock-batches' not in pages
