from datetime import date
from decimal import Decimal

from app.domains.intelligence.analytics.service import AnalyticsService


def test_metric_periods_compare_same_number_of_days():
    service = AnalyticsService()
    start, end, previous_start, previous_end = service._metric_periods(date(2026, 8, 24))
    assert start == date(2026, 8, 1)
    assert end == date(2026, 8, 24)
    assert previous_start == date(2026, 7, 1)
    assert previous_end == date(2026, 7, 24)


def test_metric_periods_clamp_shorter_previous_month():
    service = AnalyticsService()
    start, end, previous_start, previous_end = service._metric_periods(date(2026, 3, 31))
    assert previous_start == date(2026, 2, 1)
    assert previous_end == date(2026, 2, 28)


def test_growth_handles_zero_previous_period():
    service = AnalyticsService()
    assert service._growth(Decimal('250'), Decimal('0')) == Decimal('100')
    assert service._growth(Decimal('0'), Decimal('0')) == Decimal('0')
    assert service._growth(Decimal('120'), Decimal('100')) == Decimal('20.00')


def test_module_metric_supports_kpi_section():
    from app.domains.intelligence.analytics.schema import ModuleMetricItem
    item = ModuleMetricItem(key="documents", label="Documents", value=4, section="Sales Overview")
    assert item.section == "Sales Overview"


def test_previous_kpi_sections_are_kept_in_service_source():
    from pathlib import Path
    source = (Path(__file__).parents[1] / "app" / "domains" / "intelligence" / "analytics" / "service.py").read_text(encoding="utf-8")
    for label in ["Business Overview", "Sales Overview", "Inventory Overview", "Customer Overview", "Expense Register"]:
        assert label in source
