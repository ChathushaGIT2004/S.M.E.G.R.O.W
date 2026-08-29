from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def test_ai_automation_router_is_registered():
    text = read("app/api/router.py")
    assert "ai_automation_router" in text
    assert "ai_automation_router" in text
    assert "api_router.include_router(child)" in text


def test_scheduler_starts_and_stops_with_backend():
    text = read("app/main.py")
    assert "start_ai_scheduler()" in text
    assert "stop_ai_scheduler()" in text


def test_legacy_journal_interpretation_no_longer_calls_missing_ml_method():
    text = read("app/domains/accounting/core/router.py")
    assert "journal_narrative_service.explain_text(text)" in text
    assert "journal_interpretation(" not in text


def test_requirements_include_runtime_dependencies():
    text = (ROOT / "requirements.txt").read_text(encoding="utf-8").lower()
    for dep in ["httpx", "openpyxl", "reportlab", "apscheduler"]:
        assert dep in text


def test_ml_client_preserves_model_error_status():
    text = read("app/integrations/ml_client.py")
    assert "status_code=response.status_code" in text
    assert 'status_code=504' in text
