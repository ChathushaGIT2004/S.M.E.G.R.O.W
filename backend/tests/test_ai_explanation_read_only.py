from pathlib import Path

from app.domains.intelligence.explanation.provider import ExplanationProvider
from app.domains.intelligence.explanation.schema import AIExplanationRead, InsightMetric

ROOT = Path(__file__).resolve().parents[1]


def test_router_is_get_only():
    text = (ROOT / "app" / "domains" / "intelligence" / "explanation" / "router.py").read_text(encoding="utf-8")
    assert "@router.post" not in text
    assert "@router.put" not in text
    assert "@router.patch" not in text
    assert "@router.delete" not in text
    assert text.count("@router.get") == 2


def test_explanation_service_has_no_db_write_calls():
    text = (ROOT / "app" / "domains" / "intelligence" / "explanation" / "service.py").read_text(encoding="utf-8")
    for marker in ["db.add(", "db.commit(", "db.delete(", "db.flush(", "db.rollback("]:
        assert marker not in text


def test_explanation_uses_saved_ai_instead_of_rerunning_ml():
    text = (ROOT / "app" / "domains" / "intelligence" / "explanation" / "service.py").read_text(encoding="utf-8")
    assert "MLClient(" not in text
    assert "latest_insight(" in text
    assert "LATEST_SAVED_AI_INSIGHTS" in text


def test_fallback_provider_requires_no_external_api(monkeypatch):
    monkeypatch.setenv("AI_EXPLANATION_PROVIDER", "FALLBACK")
    p = ExplanationProvider()
    text, provider = p.explain(
        domain="sales",
        context={"revenue": 1000},
        fallback_text="Trusted fallback",
        language="en",
    )
    assert text == "Trusted fallback"
    assert provider == "FALLBACK"


def test_response_schema_supports_single_unified_output():
    item = AIExplanationRead(
        domain="SALES",
        title="Sales Performance Explanation",
        severity="INFO",
        metrics=[InsightMetric(label="Revenue", value=1000, unit="LKR")],
        explanation="Revenue was Rs. 1,000.",
        recommendations=["Continue monitoring the trend."],
        provider="FALLBACK",
    )
    assert item.domain == "SALES"
    assert item.metrics[0].unit == "LKR"


def test_fast_defaults_use_fallback_and_short_ollama_timeout(monkeypatch):
    monkeypatch.delenv("AI_EXPLANATION_PROVIDER", raising=False)
    monkeypatch.delenv("OLLAMA_TIMEOUT_SECONDS", raising=False)
    p = ExplanationProvider()
    assert p.mode == "FALLBACK"
    assert p.timeout == 8.0
