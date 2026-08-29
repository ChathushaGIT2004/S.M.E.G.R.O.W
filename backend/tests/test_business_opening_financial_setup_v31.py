from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.domains.business.businesses.schema import BusinessOpeningFinancialSetup


PROJECT = Path(__file__).resolve().parents[2]


def test_opening_setup_schema_accepts_existing_business_position():
    payload = BusinessOpeningFinancialSetup(
        business_stage="EXISTING",
        cash_on_hand=Decimal("100000"),
        bank_balance=Decimal("250000"),
        inventory_value=Decimal("150000"),
        accounts_receivable=Decimal("50000"),
        owner_capital=Decimal("300000"),
        assets=[
            {"name": "Grinding machine", "category": "EQUIPMENT", "current_value": "400000"},
            {"name": "Delivery van", "category": "VEHICLE", "current_value": "800000"},
        ],
        liabilities=[
            {"name": "Vehicle loan", "liability_type": "LOAN", "outstanding_amount": "500000"},
            {"name": "Supplier balance", "liability_type": "SUPPLIER_PAYABLE", "outstanding_amount": "100000"},
        ],
    )
    assert payload.owner_capital == Decimal("300000")
    assert len(payload.assets) == 2
    assert len(payload.liabilities) == 2


def test_opening_setup_schema_rejects_negative_balances():
    with pytest.raises(ValidationError):
        BusinessOpeningFinancialSetup(cash_on_hand=Decimal("-1"))


def test_business_creation_routes_to_opening_financial_setup():
    service = (PROJECT / "backend/app/domains/business/businesses/service.py").read_text(encoding="utf-8")
    router = (PROJECT / "backend/app/domains/business/businesses/router.py").read_text(encoding="utf-8")
    assert 'next_action="OPENING_FINANCIAL_SETUP"' in service
    assert '@router.post("/opening-financial-position"' in router


def test_opening_setup_uses_accounting_equation_and_retained_earnings_bridge():
    service = (PROJECT / "backend/app/domains/business/businesses/service.py").read_text(encoding="utf-8")
    assert "owner_equity = total_assets - liability_total" in service
    assert "retained = owner_equity - owner_capital" in service
    assert "AccountCode.RETAINED_EARNINGS" in service
    assert "AccountCode.OWNER_CAPITAL" in service
    assert "create_opening_balance_journal" in service


def test_opening_setup_creates_existing_assets_without_duplicate_purchase_journal():
    service = (PROJECT / "backend/app/domains/business/businesses/service.py").read_text(encoding="utf-8")
    assert 'funding_source="OPENING_BALANCE"' in service
    assert "entity = Asset(" in service
    assert "loan = Loan(" in service
    assert 'received_to="OPENING_BALANCE"' in service


def test_startup_upgrades_existing_business_table():
    init_db = (PROJECT / "backend/app/core/init_db.py").read_text(encoding="utf-8")
    assert "def ensure_business_opening_financial_columns" in init_db
    assert "    ensure_business_opening_financial_columns()" in init_db
    assert "opening_financial_profile JSONB" in init_db


def test_login_frontend_has_guided_opening_financial_wizard():
    page_data = (PROJECT / "frontend/src/features/public/pages.js").read_text(encoding="utf-8")
    auth_js = (PROJECT / "frontend/public/legacy/js/auth.js").read_text(encoding="utf-8")
    for marker in [
        "openingFinancialSetup",
        "openingCash",
        "openingBank",
        "openingInventory",
        "openingReceivables",
        "openingCapital",
        "openingAssets",
        "openingLiabilities",
        "openingTotalAssets",
        "openingOwnerEquity",
    ]:
        assert marker in page_data
    assert 'rawRequest("/business/opening-financial-position"' in auth_js
    assert "updateOpeningFinancialSummary" in auth_js
    assert "smegrow_pending_business_setup" in auth_js
