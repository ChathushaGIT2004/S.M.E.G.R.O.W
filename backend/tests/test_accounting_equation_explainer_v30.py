from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PAGES = ROOT / "frontend" / "public" / "legacy" / "js" / "pages.js"
CSS = ROOT / "frontend" / "public" / "assets" / "css" / "app.css"


def test_accounting_page_leads_with_financial_position_and_profit_equations():
    src = PAGES.read_text(encoding="utf-8")
    assert 'Accounting Made Clear' in src
    assert '1. Financial Position' in src
    assert 'Assets' in src and 'Liabilities' in src and 'Owner&apos;s Equity' in src
    assert '2. Profit' in src
    assert 'Total Income' in src and 'Total Expenses' in src
    assert 'Income − Expenses' in src


def test_accounting_explainer_uses_real_posted_statement_endpoints():
    src = PAGES.read_text(encoding="utf-8")
    assert '/accounting/reports/income-statement?start_date=${yearStart()}&end_date=${today()}' in src
    assert '/accounting/reports/balance-sheet?as_of_date=${today()}' in src
    assert 'These figures come from POSTED accounting journals' in src


def test_accounting_explainer_does_not_present_assets_minus_capital_liabilities_as_formal_profit():
    src = PAGES.read_text(encoding="utf-8")
    assert 'Do not treat <b>Assets − (Liabilities + Capital)</b> as the formal profit calculation.' in src
    assert 'Owner&apos;s Equity</b><span>=</span><span>Capital</span>' in src
    assert 'Current Profit / Loss' in src
    assert 'Drawings' in src


def test_accounting_equation_styles_are_present():
    css = CSS.read_text(encoding="utf-8")
    assert '.accounting-equation-row' in css
    assert '.accounting-profit-bridge' in css
    assert '.accounting-equity-breakdown' in css
    assert '.accounting-equity-formula' in css
