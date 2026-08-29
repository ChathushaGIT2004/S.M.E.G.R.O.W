from __future__ import annotations

from copy import deepcopy


DEFAULT_INVOICE_SETTINGS = {
    "invoice_prefix": "INV",
    "quotation_prefix": "QUO",
    "default_due_days": 7,
    "default_payment_terms": "Payment due within 7 days.",
    "default_notes": "Thank you for your business.",
    "invoice_footer": "Powered by SMEGROW",
    "show_logo": True,
    "show_registration_number": True,
    "show_tax_id": True,
    "show_bank_details": True,
    "show_product_images": True,
    "template": "MODERN",
}

DEFAULT_BRANDING = {
    "accent_color": "#2468AA",
    "invoice_style": "MODERN",
}


def merged_invoice_settings(value: dict | None) -> dict:
    out = deepcopy(DEFAULT_INVOICE_SETTINGS)
    if value:
        out.update(value)
    return out


def merged_branding(value: dict | None) -> dict:
    out = deepcopy(DEFAULT_BRANDING)
    if value:
        out.update(value)
    return out


def business_snapshot(business) -> dict:
    return {
        "business_id": business.business_id,
        "name": business.name,
        "legal_name": getattr(business, "legal_name", None),
        "registration_no": business.registration_no,
        "tax_id": getattr(business, "tax_id", None),
        "address": business.address,
        "contact_number": business.contact_number,
        "email": business.email,
        "website": business.website,
        "industry": business.industry,
        "currency": getattr(business, "currency", None) or "LKR",
        "logo_url": getattr(business, "logo_url", None),
        "bank_details": deepcopy(getattr(business, "bank_details", None) or {}),
        "branding": merged_branding(getattr(business, "branding", None)),
    }
