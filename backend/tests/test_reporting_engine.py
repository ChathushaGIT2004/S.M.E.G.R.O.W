from io import BytesIO

from app.domains.reporting.reports.catalog import STANDARD_REPORTS, catalog_payload
from app.domains.reporting.reports.engine import engine
from app.domains.reporting.reports.exporter import exporter
from app.domains.reporting.reports.schema import ReportConfiguration
from app.security.permission_resolver import permission_resolver


def test_professional_accounting_report_catalog_is_complete():
    keys = {x[0] for x in STANDARD_REPORTS}
    required = {
        "income-statement", "balance-sheet", "cash-flow", "trial-balance",
        "general-ledger", "journal-entries", "account-ledger",
        "accounts-receivable", "receivables-aging", "accounts-payable",
        "payables-aging", "asset-register", "loan-liability", "equity",
        "tax-summary", "payroll-summary",
    }
    assert required.issubset(keys)


def test_custom_report_catalog_has_fields_metrics_grouping_and_exports():
    data = catalog_payload()
    assert {"sales", "inventory", "customers", "suppliers", "expenses", "finance", "payroll", "assets", "tax"}.issubset(data["domains"])
    assert {"PDF", "XLSX", "CSV", "PRINT"}.issubset(data["export_formats"])
    for domain in data["domains"].values():
        assert domain["fields"]
        assert domain["metrics"]
        assert "group_by" in domain


def test_report_generation_and_export_posts_resolve_as_read_permissions():
    for path in (
        "/api/reports/generate", "/api/reports/preview",
        "/api/reports/export/pdf", "/api/reports/export/xlsx", "/api/reports/export/csv",
    ):
        assert permission_resolver.resolve("reports", "POST", path) == "REPORTS_READ"
    assert permission_resolver.resolve("reports", "POST", "/api/reports/templates") == "REPORTS_CREATE"
    assert permission_resolver.resolve("reports", "POST", "/api/reports/templates/8/run") == "REPORTS_READ"


def test_report_configuration_normalizes_domain_and_modes():
    cfg = ReportConfiguration(domain="SALES", comparison="previous_month", detail_level="detailed")
    assert cfg.domain == "sales"
    assert cfg.comparison == "PREVIOUS_MONTH"
    assert cfg.detail_level == "DETAILED"


def test_statement_rows_preserve_professional_sections_and_totals():
    data = {
        "revenue": {"4000 Sales Revenue": 1000},
        "total_revenue": 1000,
        "cost_of_sales": {"5000 Cost of Sales": 400},
        "total_cost_of_sales": 400,
        "gross_profit": 600,
        "net_profit": 500,
    }
    rows = engine._statement_rows(
        data,
        [("revenue", "Revenue"), ("cost_of_sales", "Cost of Sales")],
        [("gross_profit", "Gross Profit"), ("net_profit", "Net Profit")],
    )
    assert rows[0]["is_section"] is True
    assert any(r.get("account") == "Gross Profit" and r.get("is_total") for r in rows)
    assert any(r.get("account") == "Net Profit" and r.get("is_grand") for r in rows)


def test_csv_export_uses_preview_columns_and_rows():
    report = {
        "title": "Sales Report", "business": {"business_name": "Demo"},
        "period": {"label": "2026-08-01 – 2026-08-25"},
        "columns": [{"key": "item", "label": "Item", "format": "text"}, {"key": "amount", "label": "Amount", "format": "money"}],
        "rows": [{"item": "A", "amount": 1234.5}],
    }
    stream = exporter.csv(report)
    assert isinstance(stream, BytesIO)
    text = stream.getvalue().decode("utf-8-sig")
    assert "Sales Report" in text
    assert "1,234.50" in text or '"1,234.50"' in text
