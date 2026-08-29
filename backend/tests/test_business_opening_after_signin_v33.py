from pathlib import Path
import json

PROJECT = Path(__file__).resolve().parents[2]


def login_html() -> str:
    src = (PROJECT / "frontend 2/src/pageData.js").read_text(encoding="utf-8")
    prefix = "const BASE_PAGE_DATA = "
    start = src.index(prefix) + len(prefix)
    end = src.index(";\n\nexport const PAGE_DATA", start)
    return json.loads(src[start:end])["/login"]["html"]


def test_owner_business_selection_checks_opening_setup_before_dashboard():
    auth_js = (PROJECT / "frontend 2/public/legacy/js/auth.js").read_text(encoding="utf-8")
    assert "async function maybeRunOpeningFinancialSetup" in auth_js
    assert 'rawRequest("/business/current"' in auth_js
    assert "await maybeRunOpeningFinancialSetup(data)" in auth_js
    assert 'String(context.role||"").toUpperCase()!=="OWNER"' in auth_js


def test_opening_guide_explains_core_accounting_concepts():
    page_data = login_html()
    for marker in [
        "Business financial guide",
        "Assets",
        "Liabilities",
        "Capital",
        "Owner's Equity",
        "openingBusinessName",
        "Save & continue to business",
    ]:
        assert marker in page_data


def test_opening_setup_does_not_stack_on_existing_posted_accounting():
    service = (PROJECT / "backend/app/domains/business/businesses/service.py").read_text(encoding="utf-8")
    assert "existing_posted_journal" in service
    assert 'JournalEntry.status == "POSTED"' in service
    assert "Opening financial setup can only be posted before normal accounting begins." in service
