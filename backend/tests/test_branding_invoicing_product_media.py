from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

from app.domains.business.businesses.branding import (
    DEFAULT_INVOICE_SETTINGS,
    business_snapshot,
    merged_invoice_settings,
)
from app.domains.sales.documents.schema import SalesDocumentCreate, SalesLineCreate
from app.domains.sales.documents.service import SalesDocumentService


ROOT = Path(__file__).resolve().parents[2]


def test_business_snapshot_freezes_branding_identity():
    business = SimpleNamespace(
        business_id=42,
        name="Demo Foods",
        legal_name="Demo Foods (Pvt) Ltd",
        registration_no="BR-42",
        tax_id="TIN-42",
        address="Colombo",
        contact_number="0110000000",
        email="hello@example.com",
        website="https://example.com",
        industry="FOOD_GROCERIES",
        currency="LKR",
        logo_url="/media/businesses/42/branding/logo.png",
        bank_details={"bank_name": "Demo Bank"},
        branding={"accent_color": "#123456"},
    )
    snap = business_snapshot(business)
    assert snap["business_id"] == 42
    assert snap["logo_url"].endswith("logo.png")
    assert snap["bank_details"]["bank_name"] == "Demo Bank"
    assert snap["branding"]["accent_color"] == "#123456"

    # Snapshot must not be a mutable alias of current business settings.
    business.bank_details["bank_name"] = "Changed Bank"
    assert snap["bank_details"]["bank_name"] == "Demo Bank"


def test_invoice_settings_merge_keeps_defaults_and_overrides():
    merged = merged_invoice_settings({"invoice_prefix": "PM", "show_product_images": False})
    assert merged["invoice_prefix"] == "PM"
    assert merged["show_product_images"] is False
    assert merged["quotation_prefix"] == DEFAULT_INVOICE_SETTINGS["quotation_prefix"]
    assert merged["default_due_days"] == 7


def test_sales_schema_supports_professional_invoice_fields():
    payload = SalesDocumentCreate(
        document_type="INVOICE",
        document_date=date.today(),
        due_date=date.today() + timedelta(days=7),
        payment_terms="Payment due within 7 days.",
        lines=[SalesLineCreate(item_name="Manual service", quantity=1, unit_price=Decimal("1000"))],
    )
    assert payload.due_date is not None
    assert payload.payment_terms.startswith("Payment due")
    assert len(payload.lines) == 1


def test_overdue_is_display_only_and_does_not_mutate_document_status():
    document = SimpleNamespace(
        document_type="INVOICE",
        due_date=date.today() - timedelta(days=1),
        remaining_amount=Decimal("500.00"),
        document_status="ISSUED",
    )
    service = SalesDocumentService()
    assert service._document_is_overdue(document) is True
    assert service._display_status(document) == "OVERDUE"
    assert document.document_status == "ISSUED"


def test_media_and_snapshot_wiring_exists():
    inventory_router = (ROOT / "backend/app/domains/inventory/items/router.py").read_text(encoding="utf-8")
    business_router = (ROOT / "backend/app/domains/business/businesses/router.py").read_text(encoding="utf-8")
    sale_model = (ROOT / "backend/app/models/item.py").read_text(encoding="utf-8")
    main = (ROOT / "backend/app/main.py").read_text(encoding="utf-8")
    assert "/images/upload" in inventory_router
    assert "/current/logo" in business_router
    assert "image_snapshot" in sale_model
    assert 'app.mount("/media"' in main


def test_frontend_has_logo_product_media_and_full_page_sales_workspace():
    pages = (ROOT / "frontend/public/legacy/js/pages.js").read_text(encoding="utf-8")
    entity = (ROOT / "frontend/public/legacy/js/ai-explanation.js").read_text(encoding="utf-8")
    pos_html = (ROOT / "frontend/src/features/sales/pages.js").read_text(encoding="utf-8")
    pos_js = (ROOT / "frontend/public/legacy/js/sales-pos.js").read_text(encoding="utf-8")
    view_html = (ROOT / "frontend/src/features/sales/pages.js").read_text(encoding="utf-8")
    view_js = (ROOT / "frontend/public/legacy/js/sales-document.js").read_text(encoding="utf-8")
    assert "Upload Logo" in pages
    assert "/sales/new?type=INVOICE" in pages
    assert "Sales Workspace" in pos_html
    assert "productGrid" in pos_html
    assert "Create & Issue" in pos_js
    assert "/sales/document?id=" in pos_js
    assert "Payment History" in view_js
    assert "documentPaper" in view_html
    assert "Product Images" in entity
    assert "productImageUploadForm" in entity


def test_image_signature_validation_rejects_mismatched_content():
    from app.core.media_storage import _matches_image_signature
    assert _matches_image_signature(b"\x89PNG\r\n\x1a\nrest", "image/png") is True
    assert _matches_image_signature(b"not-a-png", "image/png") is False
    assert _matches_image_signature(b"\xff\xd8\xffrest", "image/jpeg") is True
    assert _matches_image_signature(b"RIFFxxxxWEBPrest", "image/webp") is True


def test_media_routes_resolve_to_update_permissions():
    from app.security.permission_resolver import permission_resolver
    assert permission_resolver.resolve("business", "POST", "/api/business/current/logo") == "BUSINESS_UPDATE"
    assert permission_resolver.resolve("inventories", "POST", "/api/inventories/7/images/upload") == "INVENTORIES_UPDATE"
    assert permission_resolver.resolve("inventories", "POST", "/api/inventories/7/images/abc/primary") == "INVENTORIES_UPDATE"
    assert permission_resolver.resolve("inventories", "DELETE", "/api/inventories/7/images/abc") == "INVENTORIES_UPDATE"
