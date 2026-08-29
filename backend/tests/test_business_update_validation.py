from app.domains.business.businesses.schema import BusinessCreate, BusinessUpdate


def test_business_update_accepts_blank_optional_email_as_none():
    payload = BusinessUpdate(email="   ")
    assert payload.email is None


def test_business_update_trims_optional_values_and_currency():
    payload = BusinessUpdate(
        legal_name="  Example Holdings  ",
        registration_no="  BR-123  ",
        currency=" lkr ",
    )
    assert payload.legal_name == "Example Holdings"
    assert payload.registration_no == "BR-123"
    assert payload.currency == "LKR"


def test_business_update_accepts_branding_invoice_and_bank_dicts():
    payload = BusinessUpdate(
        branding={"accent_color": "#2468AA"},
        invoice_settings={"invoice_prefix": "INV", "default_due_days": 7},
        bank_details={"bank_name": "Example Bank"},
    )
    assert payload.invoice_settings["invoice_prefix"] == "INV"
    assert payload.bank_details["bank_name"] == "Example Bank"


def test_business_create_accepts_blank_optional_email_as_none():
    payload = BusinessCreate(name=" Example Business ", email="")
    assert payload.name == "Example Business"
    assert payload.email is None
