from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PAGES = ROOT / "frontend" / "public" / "legacy" / "js" / "pages.js"
AI = ROOT / "frontend" / "public" / "legacy" / "js" / "ai-explanation.js"
SERVER = ROOT / "frontend" / "server" / "index.js"
CORE = ROOT / "frontend" / "public" / "legacy" / "js" / "core.js"


def test_inventory_open_buttons_do_not_depend_on_inline_onclick():
    pages = PAGES.read_text(encoding="utf-8")
    assert 'data-do="open-entity" data-kind="product"' in pages
    assert 'onclick="SMEAIInline.openEntity(\'product\'' not in pages


def test_stock_buttons_have_programmatic_event_handlers():
    pages = PAGES.read_text(encoding="utf-8")
    ai = AI.read_text(encoding="utf-8")
    assert 'id="saveStockMovementBatch"' in pages
    assert 'saveBatchBtn.addEventListener("click",saveStockMovementBatch)' in pages
    assert 'id="cancelStockMovementBatch"' in pages
    assert 'cancelBatchBtn?.addEventListener("click",()=>load())' in pages
    assert 'id="stockBatchBack"' in pages
    assert 'document.getElementById("stockBatchBack")?.addEventListener("click",()=>load())' in pages
    assert "productAddStockBatch')?.addEventListener('click',async()" in ai


def test_create_item_continues_directly_to_full_page_initial_stock():
    pages = PAGES.read_text(encoding="utf-8")
    assert 'id="inventoryCreateForm"' in pages
    assert 'await openStockBatch(createdId);' in pages
    assert 'modal("Create Inventory Item"' not in pages
    assert 'modal(`Add Stock · ${product.name}`' not in pages
    assert 'if(!inventoryStockOpener && state.page==="inventory")' in pages


def test_smart_price_calculator_is_optional_on_stock_page():
    pages = PAGES.read_text(encoding="utf-8")
    assert 'id="enableSmartPriceCalculator"' in pages
    assert 'id="smartCalculatorTools"' in pages
    assert 'id="smartPricingReport"' in pages
    assert 'smartTools.hidden=!enabled' in pages
    assert 'smartReport.hidden=!enabled' in pages
    assert 'desired_gross_margin_percent:smartToggle?.checked?v.desiredMargin:null' in pages
    assert 'if(smartToggle?.checked)' in pages
    assert 'v.selling+0.005<v.minimum' in pages


def test_csp_remains_strict_and_generic_cancel_is_not_inline_script():
    server = SERVER.read_text(encoding="utf-8")
    core = CORE.read_text(encoding="utf-8")
    assert 'scriptSrcAttr:["\'none\'"]' in server
    assert 'data-modal-close>Cancel</button>' in core
