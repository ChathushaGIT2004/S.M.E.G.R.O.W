from pathlib import Path


def test_stock_batch_columns_are_upgraded_at_startup():
    src = Path("app/core/init_db.py").read_text(encoding="utf-8")
    assert "def ensure_stock_movement_batch_columns():" in src
    assert "ADD COLUMN IF NOT EXISTS selling_price" in src
    assert "ADD COLUMN IF NOT EXISTS cost_breakdown" in src
    assert "ADD COLUMN IF NOT EXISTS total_batch_cost" in src
    assert "ADD COLUMN IF NOT EXISTS pricing_snapshot" in src
    create_tables = src.split("def create_tables():", 1)[1]
    assert "ensure_stock_movement_batch_columns()" in create_tables


def test_new_physical_item_continues_to_initial_stock():
    src = Path("../frontend/public/legacy/js/pages.js").read_text(encoding="utf-8")
    assert "Create Item & Add Initial Stock" in src
    assert "await openStockBatch(createdId)" in src
    assert "try{product=await api(`/inventories/${Number(inventoryId)}`)}catch{}" in src
    assert 'savedMovement=await api("/stock-movements"' in src
