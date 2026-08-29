from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PAGES = ROOT / "frontend" / "public" / "legacy" / "js" / "pages.js"
AI = ROOT / "frontend" / "public" / "legacy" / "js" / "ai-explanation.js"


def test_inventory_is_item_centric_and_stock_is_added_inside_item():
    pages = PAGES.read_text(encoding="utf-8")
    assert 'pageHead("Inventory Items"' in pages
    assert 'Each product or material appears once.' in pages
    assert 'Open Item</button>' in pages
    assert 'f.current_stock=0' in pages
    assert 'Create Item & Add Initial Stock' in pages
    assert 'await openStockBatch(createdId)' in pages
    assert 'Step 2: add its initial stock.' in pages
    assert 'Initial Stock & Price' in pages
    assert 'return {load,openStockBatch};' in pages


def test_product_detail_loads_and_renders_stock_batches():
    ai = AI.read_text(encoding="utf-8")
    assert '/stock-movements/inventory/${id}?limit=500' in ai
    assert 'class="product-stock-panel"' in ai
    assert '<h3>Stock Batches</h3>' in ai
    assert 'id="productAddStockBatch"' in ai
    assert 'selling_price' in ai
    assert 'cost_breakdown' in ai
    assert 'pricing_snapshot' in ai
    assert 'Qty Added' in ai
