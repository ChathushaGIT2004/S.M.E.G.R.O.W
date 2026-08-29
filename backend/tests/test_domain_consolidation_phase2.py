from pathlib import Path


def test_phase2_reaches_40_tables_and_removes_storage_duplicates():
    from app.core.base import Base
    import app.models  # noqa: F401
    removed = {
        "capital_contributions", "loan_payments", "feedbacks",
        "accounting_settings", "accounting_events", "report_runs",
        "business_tax_registrations", "tax_update_sources",
    }
    assert len(Base.metadata.tables) == 40
    assert not (removed & set(Base.metadata.tables))


def test_consolidated_destinations_exist():
    from app.models.business import Business
    from app.models.accounting import JournalEntry
    assert hasattr(Business, "accounting_config")
    assert hasattr(Business, "tax_profile")
    assert hasattr(JournalEntry, "event_type")
    assert hasattr(JournalEntry, "event_metadata")
    assert hasattr(JournalEntry, "event_status")


def test_phase2_migration_is_present():
    migration = Path("migrations/2026_08_26_domain_consolidation_phase2.sql")
    text = migration.read_text(encoding="utf-8")
    for table in ("accounting_settings", "accounting_events", "report_runs", "business_tax_registrations", "tax_update_sources"):
        assert f"DROP TABLE IF EXISTS {table}" in text
