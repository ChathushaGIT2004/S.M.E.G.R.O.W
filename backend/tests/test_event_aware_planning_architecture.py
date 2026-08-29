from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parent


def text(path):
    return (PROJECT / path).read_text(encoding="utf-8")


def test_ml_endpoint_and_client_are_wired():
    inference = text("ml/api/routers/inference.py")
    client = text("backend/app/integrations/ml_client.py")
    assert '/analysis/event-aware-planning' in inference
    assert 'def event_aware_planning' in client


def test_event_planning_is_saved_and_scheduled():
    insight = text("backend/app/domains/intelligence/insights/service.py")
    policy = text("backend/app/domains/intelligence/automation/policy.py")
    automation = text("backend/app/domains/intelligence/automation/service.py")
    assert 'prediction_type="EVENT_AWARE_PLANNING"' in insight
    assert '"EVENT_AWARE_PLANNING"' in policy
    assert 'generate_event_aware_planning' in automation


def test_event_planning_reaches_business_sales_inventory_domains():
    policy = text("backend/app/domains/intelligence/automation/policy.py")
    assert '"business": ["SALES_FORECAST", "BUSINESS_SCORE", "FINANCIAL_ANOMALY", "EVENT_AWARE_PLANNING"]' in policy
    assert '"sales": ["SALES_FORECAST", "EVENT_AWARE_PLANNING"]' in policy
    assert '"EVENT_AWARE_PLANNING",\n        "DEMAND_FORECAST"' in policy


def test_frontend_hides_technical_model_labels_and_renders_event_context():
    js = text("frontend/public/legacy/js/ai-explanation.js")
    assert "eventPlanning(auto)" in js
    assert "Products to prepare" in js
    assert "additional_stock_needed" in js
    assert "Do not increase automatically" in js
    assert "M19" not in js
