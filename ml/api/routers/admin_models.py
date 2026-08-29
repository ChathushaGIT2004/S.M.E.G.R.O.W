from __future__ import annotations

import os
import secrets

from fastapi import APIRouter, Header, HTTPException

from ml.core.admin_training import list_models, model_detail, start_training, training_run

router = APIRouter(prefix="/admin/models", tags=["ML Administration"])


def require_internal_key(x_smegrow_ml_admin_key: str | None = Header(default=None)) -> None:
    expected = os.getenv("SMEGROW_ML_ADMIN_KEY", "").strip()
    if not expected:
        raise HTTPException(status_code=503, detail="SMEGROW_ML_ADMIN_KEY is not configured on the ML service.")
    if not x_smegrow_ml_admin_key or not secrets.compare_digest(x_smegrow_ml_admin_key, expected):
        raise HTTPException(status_code=403, detail="ML administrator key is invalid.")


@router.get("")
def models(x_smegrow_ml_admin_key: str | None = Header(default=None)):
    require_internal_key(x_smegrow_ml_admin_key)
    return {"success": True, "models": list_models()}


# Keep this static route before /{model_id} so FastAPI does not treat
# "training" as a model id.
@router.get("/training/{run_id}/status")
def train_status(run_id: str, x_smegrow_ml_admin_key: str | None = Header(default=None)):
    require_internal_key(x_smegrow_ml_admin_key)
    try:
        return {"success": True, "training_run": training_run(run_id)}
    except KeyError:
        raise HTTPException(status_code=404, detail="Training run was not found.")


@router.get("/{model_id}")
def model(model_id: str, x_smegrow_ml_admin_key: str | None = Header(default=None)):
    require_internal_key(x_smegrow_ml_admin_key)
    try:
        return {"success": True, "model": model_detail(model_id.upper())}
    except KeyError:
        raise HTTPException(status_code=404, detail="ML model is not registered.")


@router.post("/{model_id}/train")
def train(model_id: str, x_smegrow_ml_admin_key: str | None = Header(default=None)):
    require_internal_key(x_smegrow_ml_admin_key)
    try:
        return {"success": True, "training_run": start_training(model_id.upper())}
    except KeyError:
        raise HTTPException(status_code=404, detail="ML model is not registered.")
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
