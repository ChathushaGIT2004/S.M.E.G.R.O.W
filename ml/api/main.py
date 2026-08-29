from pathlib import Path
from dotenv import load_dotenv

_ML_DIR = Path(__file__).resolve().parents[1]
_REPO_ROOT = _ML_DIR.parent
load_dotenv(_REPO_ROOT / ".env", override=False)
load_dotenv(_ML_DIR / ".env", override=False)

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from ml.api.routers.inference import router as inference_router
from ml.api.routers.admin_models import router as admin_models_router
app=FastAPI(title="SMEGROW ML Service",version="1.0.0")
app.add_middleware(CORSMiddleware,allow_origins=[],allow_credentials=False,allow_methods=["GET","POST"],allow_headers=["*"])
@app.get("/health")
def health(): return {"success":True,"service":"SMEGROW ML","version":"1.0.0"}
app.include_router(inference_router)
app.include_router(admin_models_router)
