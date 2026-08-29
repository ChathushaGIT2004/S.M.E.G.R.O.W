from pathlib import Path

import pytest
from fastapi import HTTPException

from app.domains.inventory.items.service import service


ROOT = Path(__file__).resolve().parents[2]
PAGES = ROOT / "frontend" / "public" / "legacy" / "js" / "pages.js"
PRODUCT_VIEW = ROOT / "frontend" / "public" / "legacy" / "js" / "ai-explanation.js"


def test_inventory_status_normalization_is_restricted():
    assert service._normalize_status("active") == "ACTIVE"
    assert service._normalize_status("INACTIVE") == "INACTIVE"
    assert service._normalize_status(" archived ") == "ARCHIVED"
    with pytest.raises(HTTPException) as exc:
        service._normalize_status("DELETED")
    assert exc.value.status_code == 400


def test_inventory_page_has_advanced_filters():
    text = PAGES.read_text(encoding="utf-8")
    for control in (
        "inventorySearch",
        "inventoryTypeFilter",
        "inventoryStatusFilter",
        "inventoryStockFilter",
        "inventoryMovementFilter",
        "inventoryPricingFilter",
        "inventoryAttentionFilter",
        "inventoryFilterClear",
    ):
        assert control in text
    assert "applyInventoryFilters" in text
    assert "RETAIL_WHOLESALE" in text
    assert "LOW_STOCK" in text


def test_product_view_can_change_status_and_protect_stock_action():
    text = PRODUCT_VIEW.read_text(encoding="utf-8")
    assert "productStatusSelect" in text
    assert "productStatusSave" in text
    assert "method:'PATCH'" in text
    assert "JSON.stringify({status:next})" in text
    assert "const canStock=physical && itemStatus==='ACTIVE'" in text
