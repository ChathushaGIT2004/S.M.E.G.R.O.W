from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PAGES = ROOT / "frontend" / "public" / "legacy" / "js" / "pages.js"
AI = ROOT / "frontend" / "public" / "legacy" / "js" / "ai-explanation.js"
MODEL = ROOT / "backend" / "app" / "models" / "stock_movement.py"
SCHEMA = ROOT / "backend" / "app" / "domains" / "inventory" / "stock" / "schema.py"
SERVICE = ROOT / "backend" / "app" / "domains" / "inventory" / "stock" / "service.py"
INIT_DB = ROOT / "backend" / "app" / "core" / "init_db.py"

def test_stock_batch_persists_retail_and_wholesale_prices():
    model = MODEL.read_text(encoding="utf-8")
    schema = SCHEMA.read_text(encoding="utf-8")
    service = SERVICE.read_text(encoding="utf-8")
    assert "selling_price = Column" in model
    assert "wholesale_price = Column" in model
    assert "wholesale_price: Decimal | None" in schema
    assert "wholesale_price=batch_wholesale_price" in service

def test_stock_form_exposes_retail_and_optional_wholesale_prices():
    pages = PAGES.read_text(encoding="utf-8")
    assert '>Retail Price<' in pages
    assert 'name="wholesale_price"' in pages
    assert 'Wholesale Price <em>Optional</em>' in pages
    assert 'desiredWholesaleMarginInput' in pages
    assert 'desired_wholesale_gross_margin_percent' in pages
    assert 'wholesale_price:v.wholesaleSelling>0?v.wholesaleSelling:null' in pages

def test_product_stock_history_displays_both_batch_prices():
    ui = AI.read_text(encoding="utf-8")
    assert '<span>Retail Price</span>' in ui
    assert '<span>Wholesale Price</span>' in ui
    assert 'Latest Wholesale Price' in ui

def test_runtime_schema_adds_wholesale_price():
    init_db = INIT_DB.read_text(encoding="utf-8")
    assert "ADD COLUMN IF NOT EXISTS wholesale_price" in init_db
