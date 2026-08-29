from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
ROOT = BACKEND.parent


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def test_admin_ml_routes_are_read_only():
    router = read("backend/app/domains/system_admin/router.py")
    service = read("backend/app/domains/system_admin/service.py")
    client = read("backend/app/integrations/ml_client.py")

    assert '"/ml/models"' in router
    assert '"/ml/models/{model_id}"' in router
    assert '"/ai-runs"' in router
    assert "protected(request,db)" in router

    # Web System Administration must not expose model training controls.
    assert '"/ml/models/{model_id}/train"' not in router
    assert '"/ml/training/{run_id}"' not in router
    assert "train_ml_model" not in service
    assert "ml_training_status" not in service
    assert "ML_TRAINING_TRIGGERED" not in service
    assert "admin_train_model" not in client
    assert "admin_training_status" not in client


def test_ml_service_keeps_existing_training_workflow_outside_admin_web():
    registry = read("ml/core/admin_training.py")
    api = read("ml/api/routers/admin_models.py")

    for i in range(1, 19):
        assert f'"M{i:02d}"' in registry

    # Existing ML-side training capability remains available for the established
    # scripts/pipelines/internal operations; only the System Admin web proxy is removed.
    assert '"/{model_id}/train"' in api
    assert "start_training" in registry


def test_react_ml_operations_is_monitoring_only_and_keeps_metrics():
    app = read("system-admin/src/App.jsx")

    assert "/system-admin/ml/models" in app
    assert "/system-admin/ai-runs" in app
    assert "/system-admin/ml/training/" not in app
    assert "/train`" not in app
    assert "Train model" not in app
    assert "Retrain" not in app
    assert "Monitoring only" in app
    assert "Model registry & evaluation" in app
    assert "F1 weighted" in app
    assert "MAE" in app and "RMSE" in app and "WAPE" in app
    assert "Auto-trained per business" in app
    assert "Prediction inputs and private business insight content remain hidden" in app


def test_config_tag_and_json_editors_remain_available():
    app = read("system-admin/src/App.jsx")
    catalog = read("backend/app/config/platform_catalog.json")

    assert "Plan feature catalog" in app
    assert "Permission catalog" in app
    assert "Roles & access profiles" in app
    assert "Advanced planfeatures JSON" in app
    assert "/system-admin/configuration/catalog" in app
    assert '"feature_tags"' in catalog
    assert '"permission_tags"' in catalog
    assert '"role_profiles"' in catalog
