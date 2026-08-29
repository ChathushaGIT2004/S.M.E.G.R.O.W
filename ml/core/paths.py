from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
STORAGE_ROOT = REPO_ROOT / "storage"
DATASETS_ROOT = STORAGE_ROOT / "datasets"
MODELS_ROOT = STORAGE_ROOT / "models"
METRICS_ROOT = STORAGE_ROOT / "metrics"
REPORTS_ROOT = STORAGE_ROOT / "reports"

def model_data_dir(model_id: str) -> Path:
    return DATASETS_ROOT / model_id.upper()

def model_manifest(model_id: str) -> Path:
    local = model_data_dir(model_id) / "datasets.json"
    if local.exists():
        return local
    return DATASETS_ROOT / "manifests" / f"{model_id.upper()}.json"

def model_artifact_dir(model_id: str, version: str = "active") -> Path:
    path = MODELS_ROOT / model_id.upper() / version
    path.mkdir(parents=True, exist_ok=True)
    return path
