from __future__ import annotations

import json
import os
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ml.core.paths import MODELS_ROOT, REPO_ROOT

RUNS_ROOT = REPO_ROOT / "storage" / "ml_admin_runs"
RUNS_ROOT.mkdir(parents=True, exist_ok=True)

# This registry describes the real training behavior present in SMEGROW.
# Not every analytical component has an offline global training step.
MODEL_REGISTRY: dict[str, dict[str, Any]] = {
    "M01": {"name": "Temporal Context Model", "domain": "Forecasting", "training_mode": "MANUAL", "metric_family": "VALIDATION", "package": "ml.models.forecasting.m01_temporal_context", "description": "Sri Lanka seasonal/event context used by forecasting models."},
    "M02": {"name": "Global Sales Baseline Model", "domain": "Forecasting", "training_mode": "MANUAL", "metric_family": "REGRESSION", "package": "ml.models.forecasting.m02_global_sales_baseline", "description": "Global sales baseline trained from enabled external sales datasets."},
    "M03": {"name": "Peer Business Forecast Model", "domain": "Forecasting", "training_mode": "AUTO_BUSINESS", "metric_family": "REGRESSION", "package": "ml.models.forecasting.m03_peer_business_forecast", "description": "Trains automatically per business from eligible peer-business history."},
    "M04": {"name": "Peer Product Forecast Model", "domain": "Forecasting", "training_mode": "AUTO_BUSINESS", "metric_family": "REGRESSION", "package": "ml.models.forecasting.m04_peer_product_forecast", "description": "Trains automatically per business/product from peer-product history."},
    "M05": {"name": "Business Long-Term Forecast Model", "domain": "Forecasting", "training_mode": "AUTO_BUSINESS", "metric_family": "REGRESSION", "package": "ml.models.forecasting.m05_business_long_term_forecast", "description": "Business-specific long-term forecast; trained on demand when sufficient history exists."},
    "M06": {"name": "Business Short-Term Forecast Model", "domain": "Forecasting", "training_mode": "AUTO_BUSINESS", "metric_family": "REGRESSION", "package": "ml.models.forecasting.m06_business_short_term_forecast", "description": "Business-specific short-term forecast; trained on demand when sufficient history exists."},
    "M07": {"name": "Sales Ensemble Model", "domain": "Forecasting", "training_mode": "DERIVED", "metric_family": "ENSEMBLE", "package": "ml.models.forecasting.m07_sales_ensemble", "description": "Combines forecast outputs; it has no independent offline trainer."},
    "M08": {"name": "Demand Forecast Model", "domain": "Forecasting", "training_mode": "MANUAL", "metric_family": "REGRESSION", "package": "ml.models.forecasting.m08_demand_forecast", "description": "Global demand pattern plus local product-demand models."},
    "M09": {"name": "Stock Recommendation Model", "domain": "Recommendations", "training_mode": "DERIVED", "metric_family": "RULES", "package": "ml.models.recommendations.m09_stock_recommendation", "description": "Decision/recommendation service built from demand and inventory signals."},
    "M10": {"name": "Feedback Sentiment Model", "domain": "Customer Intelligence", "training_mode": "MANUAL", "metric_family": "CLASSIFICATION", "package": "ml.models.customer_intelligence.m10_feedback_sentiment", "description": "Classifies customer feedback as negative, neutral or positive."},
    "M11": {"name": "Customer Review Intelligence", "domain": "Customer Intelligence", "training_mode": "MANUAL_OPTIONAL", "metric_family": "CLASSIFICATION", "package": "ml.models.customer_intelligence.m11_customer_review_intelligence", "description": "Aspect, complaint and suggestion classifiers. Requires SMEGROW_M11_TRAINING_CSV."},
    "M12": {"name": "Business Performance Model", "domain": "Business Intelligence", "training_mode": "DERIVED", "metric_family": "ANALYTICAL", "package": "ml.models.business_intelligence.m12_business_performance", "description": "Analytical business-performance scoring; no independent offline trainer."},
    "M13": {"name": "External Risk Model", "domain": "Risk", "training_mode": "DERIVED", "metric_family": "ANALYTICAL", "package": "ml.models.risk.m13_external_risk", "description": "External/event risk analysis built from contextual signals."},
    "M14": {"name": "Expense Classification Model", "domain": "Finance", "training_mode": "MANUAL", "metric_family": "CLASSIFICATION", "package": "ml.models.finance.m14_expense_classification", "description": "Classifies business expense descriptions into accounting categories."},
    "M15": {"name": "Financial Anomaly Detection Model", "domain": "Risk", "training_mode": "AUTO_BUSINESS", "metric_family": "ANOMALY", "package": "ml.models.risk.m15_financial_anomaly", "description": "Business-specific anomaly analysis built from available financial history."},
    "M16": {"name": "Supplier Lead-Time Prediction", "domain": "Supply Chain", "training_mode": "AUTO_BUSINESS", "metric_family": "REGRESSION", "package": "ml.models.supply_chain.m16_supplier_lead_time", "description": "Supplier lead-time estimation from purchase/order history."},
    "M17": {"name": "Dynamic Reorder Prediction", "domain": "Recommendations", "training_mode": "DERIVED", "metric_family": "ANALYTICAL", "package": "ml.models.recommendations.m17_dynamic_reorder", "description": "Dynamic reorder decision using demand, lead time and stock movement."},
    "M18": {"name": "Inventory Movement Insight", "domain": "Business Intelligence", "training_mode": "AUTO_BUSINESS", "metric_family": "CLASSIFICATION", "package": "ml.models.business_intelligence.m18_inventory_movement", "description": "Classifies inventory movement such as fast, normal, slow and dead stock."},
}


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read_json(path: Path) -> Any:
    try:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        pass
    return None


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, indent=2, default=str), encoding="utf-8")
    tmp.replace(path)


def _find_metrics(model_id: str) -> tuple[dict[str, Any], dict[str, Any], int]:
    active = MODELS_ROOT / model_id / "active"
    metadata: dict[str, Any] = {}
    metrics: dict[str, Any] = {}
    instance_count = 0

    if not active.exists():
        return metadata, metrics, instance_count

    # Prefer explicit global/top-level files.
    candidates_metadata = [active / "metadata.json", active / "global_metadata.json"]
    candidates_metrics = [active / "metrics.json", active / "global_metrics.json"]
    for path in candidates_metadata:
        value = _read_json(path)
        if isinstance(value, dict):
            metadata.update(value)
    for path in candidates_metrics:
        value = _read_json(path)
        if isinstance(value, dict):
            metrics.update(value)

    # Some trainers embed metrics in metadata.
    if not metrics and isinstance(metadata.get("metrics"), dict):
        metrics = dict(metadata["metrics"])

    # Business/local models store many metadata files. Aggregate numeric metrics
    # for a platform-level operational summary without returning business data.
    local_files = [p for p in active.rglob("*metadata.json") if p not in candidates_metadata]
    instance_count = len(local_files)
    if local_files:
        latest_meta: dict[str, Any] | None = None
        latest_time = ""
        numeric: dict[str, list[float]] = {}
        for path in local_files:
            value = _read_json(path)
            if not isinstance(value, dict):
                continue
            trained = str(value.get("trained_at_utc") or "")
            if trained >= latest_time:
                latest_time = trained
                latest_meta = value
            mm = value.get("metrics") if isinstance(value.get("metrics"), dict) else {}
            for key, raw in mm.items():
                if isinstance(raw, (int, float)) and not isinstance(raw, bool):
                    numeric.setdefault(key, []).append(float(raw))
            # Some auto-trained models expose quality/training size directly
            # in metadata instead of a nested metrics object.
            for key in ("quality", "training_rows"):
                raw = value.get(key)
                if isinstance(raw, (int, float)) and not isinstance(raw, bool):
                    numeric.setdefault(key, []).append(float(raw))
        if latest_meta and not metadata:
            metadata = latest_meta
        if not metrics and numeric:
            metrics = {f"avg_{k}": sum(v) / len(v) for k, v in numeric.items() if v}

    # M11 writes one metrics object per sub-classifier. Present a concise
    # platform-level average while preserving the full nested result in detail.
    if model_id == "M11" and metrics and not any(isinstance(v, (int, float, bool)) for v in metrics.values()):
        buckets: dict[str, list[float]] = {}
        for sub in metrics.values():
            if not isinstance(sub, dict):
                continue
            for key in ("accuracy", "precision_weighted", "recall_weighted", "f1_weighted", "f1_macro"):
                raw = sub.get(key)
                if isinstance(raw, (int, float)) and not isinstance(raw, bool):
                    buckets.setdefault(key, []).append(float(raw))
        summary = {f"avg_{k}": sum(v) / len(v) for k, v in buckets.items() if v}
        if summary:
            summary["submodels"] = len([v for v in metrics.values() if isinstance(v, dict)])
            summary["details"] = metrics
            metrics = summary

    # M01 is a context engine; its meaningful result is source/context validation.
    if model_id == "M01":
        validation = _read_json(active / "validation.json")
        if isinstance(validation, dict):
            source = validation.get("source_validation") or {}
            context = validation.get("context_validation") or {}
            metrics = {
                "valid": bool(context.get("valid", False)),
                "event_records": source.get("all_event_records"),
                "event_types": source.get("event_type_count"),
                "context_rows": context.get("row_count"),
            }

    return metadata, metrics, instance_count


def _last_run_for_model(model_id: str) -> dict[str, Any] | None:
    runs = []
    for path in RUNS_ROOT.glob("*.json"):
        value = _read_json(path)
        if isinstance(value, dict) and value.get("model_id") == model_id:
            runs.append(value)
    if not runs:
        return None
    runs.sort(key=lambda x: str(x.get("created_at") or ""), reverse=True)
    return runs[0]


def model_status(model_id: str) -> dict[str, Any]:
    model_id = model_id.upper()
    spec = MODEL_REGISTRY.get(model_id)
    if not spec:
        raise KeyError(model_id)
    metadata, metrics, instance_count = _find_metrics(model_id)
    package_path = REPO_ROOT / Path(str(spec["package"]).replace(".", "/"))
    trained_at = metadata.get("trained_at_utc") or metadata.get("trained_at")
    version = metadata.get("model_version") or metadata.get("version")
    algorithm = metadata.get("algorithm") or metadata.get("model_type")
    last_run = _last_run_for_model(model_id)

    trainable = spec["training_mode"] in {"MANUAL", "MANUAL_OPTIONAL"}
    training_available = trainable
    unavailable_reason = None
    if model_id == "M11" and not os.getenv("SMEGROW_M11_TRAINING_CSV"):
        training_available = False
        unavailable_reason = "Set SMEGROW_M11_TRAINING_CSV to enable training."

    return {
        "model_id": model_id,
        **spec,
        "package_available": package_path.exists(),
        "artifact_available": (MODELS_ROOT / model_id / "active").exists(),
        "training_available": training_available,
        "training_unavailable_reason": unavailable_reason,
        "trained_at": trained_at,
        "model_version": version,
        "algorithm": algorithm,
        "metrics": metrics,
        "instance_count": instance_count,
        "last_training_run": last_run,
    }


def list_models() -> list[dict[str, Any]]:
    return [model_status(mid) for mid in sorted(MODEL_REGISTRY)]


def model_detail(model_id: str) -> dict[str, Any]:
    base = model_status(model_id)
    active = MODELS_ROOT / model_id.upper() / "active"
    sources = _read_json(active / "training_sources.json") or _read_json(active / "sources.json")
    recent_runs = []
    for path in RUNS_ROOT.glob("*.json"):
        value = _read_json(path)
        if isinstance(value, dict) and value.get("model_id") == model_id.upper():
            recent_runs.append(value)
    recent_runs.sort(key=lambda x: str(x.get("created_at") or ""), reverse=True)
    base["training_sources"] = sources
    base["training_runs"] = recent_runs[:20]
    return base


def start_training(model_id: str) -> dict[str, Any]:
    model_id = model_id.upper()
    status = model_status(model_id)
    if not status["training_available"]:
        reason = status.get("training_unavailable_reason") or (
            "This component has no independent global trainer. "
            f"Training mode is {status['training_mode']}."
        )
        raise ValueError(reason)

    last = status.get("last_training_run") or {}
    if last.get("status") in {"QUEUED", "RUNNING"}:
        raise RuntimeError(f"{model_id} already has a training run in progress.")

    run_id = f"MLTR-{uuid.uuid4().hex[:16].upper()}"
    run_file = RUNS_ROOT / f"{run_id}.json"
    run = {
        "run_id": run_id,
        "model_id": model_id,
        "status": "QUEUED",
        "created_at": utcnow(),
        "started_at": None,
        "completed_at": None,
        "error": None,
        "result": None,
    }
    _write_json(run_file, run)

    cmd = [
        sys.executable,
        "-m",
        "ml.scripts.admin_train_model",
        "--model-id",
        model_id,
        "--run-file",
        str(run_file),
    ]
    try:
        subprocess.Popen(
            cmd,
            cwd=str(REPO_ROOT),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=(getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0),
            start_new_session=(os.name != "nt"),
        )
    except Exception as exc:
        run["status"] = "FAILED"
        run["completed_at"] = utcnow()
        run["error"] = f"Could not start trainer: {exc}"
        _write_json(run_file, run)
        raise
    return run


def training_run(run_id: str) -> dict[str, Any]:
    clean = "".join(c for c in run_id if c.isalnum() or c in {"-", "_"})
    path = RUNS_ROOT / f"{clean}.json"
    value = _read_json(path)
    if not isinstance(value, dict):
        raise KeyError(run_id)
    return value
