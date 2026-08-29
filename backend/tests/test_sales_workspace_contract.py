from datetime import date
from decimal import Decimal

from app.domains.sales.documents.schema import SalesDocumentCreate


def test_pos_invoice_payload_matches_sales_document_contract():
    payload = SalesDocumentCreate.model_validate({
        "document_type": "INVOICE",
        "document_date": str(date.today()),
        "customer_id": 10,
        "due_date": str(date.today()),
        "sale_channel": "SHOP",
        "currency": "LKR",
        "payment_terms": "Payment due within 7 days.",
        "notes": "POS workspace test",
        "lines": [
            {
                "inventory_id": 100,
                "quantity": 2,
                "unit_price": 1500,
                "price_type": "selling_price",
                "discount_amount": 100,
                "tax_amount": 0,
            },
            {
                "item_name": "Delivery service",
                "quantity": 1,
                "unit_price": 500,
                "discount_amount": 0,
                "tax_amount": 0,
            },
        ],
    })

    assert payload.document_type == "INVOICE"
    assert payload.lines[0].inventory_id == 100
    assert payload.lines[0].quantity == Decimal("2")
    assert payload.lines[1].inventory_id is None
    assert payload.lines[1].item_name == "Delivery service"


def test_pos_quotation_payload_supports_expiry_without_due_date():
    payload = SalesDocumentCreate.model_validate({
        "document_type": "QUOTATION",
        "document_date": str(date.today()),
        "expiry_date": str(date.today()),
        "sale_channel": "PHONE",
        "lines": [{
            "item_name": "Custom service",
            "quantity": 1,
            "unit_price": 2500,
        }],
    })

    assert payload.document_type == "QUOTATION"
    assert payload.expiry_date == date.today()
    assert payload.due_date is None
