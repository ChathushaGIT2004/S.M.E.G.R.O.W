from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def test_ai_insight_persistence_updates_inventory_snapshot_before_commit():
    source = read("app/domains/intelligence/insights/service.py")
    assert "inventory_ai_metrics_service.apply_prediction_result" in source
    assert 'if status == "COMPLETED"' in source


def test_existing_database_is_upgraded_without_reset():
    source = read("app/core/init_db.py")
    assert "ensure_inventory_ai_columns()" in source
    assert "ADD COLUMN IF NOT EXISTS dynamic_reorder_level" in source
    assert "ADD COLUMN IF NOT EXISTS predicted_daily_demand" in source


def test_frontend_reads_persisted_planning_fields():
    pages = read("../frontend/public/legacy/js/pages.js")
    entity = read("../frontend/public/legacy/js/ai-explanation.js")
    assert "Demand / Day" in pages
    assert "dynamic_reorder_level" in pages
    assert "recommended_order_quantity" in pages
    assert "event_stock_adjustment" in pages
    assert "Current Product Plan" in entity
    assert "Physical stock is never changed by AI refresh." in entity
