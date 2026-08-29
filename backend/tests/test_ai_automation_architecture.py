from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def test_explanation_reads_saved_ai_instead_of_rerunning_ml():
    text = read("app/domains/intelligence/explanation/service.py")
    assert "MLClient(" not in text
    assert "latest_insight(" in text
    assert "LATEST_SAVED_AI_INSIGHTS" in text


def test_automation_routes_include_read_and_premium_refresh():
    text = read("app/domains/intelligence/automation/router.py")
    assert '@router.get("/latest/{domain}"' in text
    assert '@router.get("/status"' in text
    assert '@router.get("/runs"' in text
    assert '@router.post("/refresh/{domain}"' in text


def test_scheduler_has_daily_and_weekly_jobs():
    text = read("app/domains/intelligence/automation/scheduler.py")
    assert 'id="smegrow_ai_daily"' in text
    assert 'id="smegrow_ai_weekly"' in text
    assert "pg_try_advisory_lock" in text


def test_on_demand_is_premium_by_default():
    text = read("app/domains/intelligence/automation/policy.py")
    assert '"PREMIUM" in plan_name' in text
    assert '"PRO" in plan_name' in text
    assert 'on_demand_limit_per_day' in text
    assert 'on_demand_cooldown_seconds' in text


def test_model_run_table_is_new_audit_table():
    text = read("app/models/ai_model_run.py")
    assert '__tablename__ = "ai_model_runs"' in text
    assert 'run_type = Column' in text
    assert 'request_id = Column' in text
    assert 'duration_ms = Column' in text
    assert 'insight_id = Column' in text
