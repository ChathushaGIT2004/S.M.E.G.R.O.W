from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
AI_JS = ROOT / 'frontend' / 'public' / 'legacy' / 'js' / 'ai-explanation.js'
APP_CSS = ROOT / 'frontend' / 'public' / 'assets' / 'css' / 'app.css'


def test_product_view_uses_full_page_workspace_not_modal():
    js = AI_JS.read_text(encoding='utf-8')
    assert "if(kind==='product')return openProductPage(id);" in js
    assert 'inventory-editor-page product-view-page' in js
    assert 'productViewBack' in js
    assert 'productViewAddStock' in js


def test_product_view_shows_retail_wholesale_and_batches():
    js = AI_JS.read_text(encoding='utf-8')
    assert 'Retail Price' in js
    assert 'Wholesale Price' in js
    assert 'Current Product Economics' in js
    assert 'Stock Batches' in js
    assert 'Retail Profit / Unit' in js
    assert 'Wholesale Profit / Unit' in js


def test_product_view_has_clean_responsive_styles():
    css = APP_CSS.read_text(encoding='utf-8')
    for token in ['.product-view-page', '.product-view-hero', '.product-view-kpis', '.product-view-grid', '.product-pricing-report']:
        assert token in css


def test_product_information_is_primary_and_detailed_price_shape_is_supported():
    js = AI_JS.read_text(encoding='utf-8')
    assert 'Product Information' in js
    assert 'record.current_price||record.price?.current||{}' in js
    assert js.index('Product Information') < js.index('Item Status')
    for label in ['Product Name', 'Item Type', 'SKU / Serial', 'Description', 'Created', 'Last Updated']:
        assert label in js
