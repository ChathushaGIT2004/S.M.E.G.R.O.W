from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from app.security.middleware import SecurityMiddleware

from app.core.exception_handlers import register_exception_handlers
from app.core.config import settings
from app.core.init_db import create_tables, reset_database

from app.api.router import api_router
from app.internal_api.ml_data.router import router as ml_data_router
from app.domains.sales.public_invoice_router import router as public_invoice_router
from app.domains.business.public_invitation_router import router as public_business_invitation_router
from app.domains.business.public_business_types_router import router as public_business_types_router
from app.domains.intelligence.automation.scheduler import start_ai_scheduler, stop_ai_scheduler
from app.core.media_storage import ensure_media_root


ensure_media_root()

app = FastAPI(
    title="SMEGROW API",
    version="1.0.0",
)


# ============================================================
# CORS
# ============================================================





app.add_middleware(
    
    CORSMiddleware,
    allow_origins=list(dict.fromkeys([
        "http://127.0.0.1:5500",
        "http://localhost:5500",
        str(settings.PUBLIC_APP_URL).rstrip("/"),
        str(settings.ADMIN_APP_URL).rstrip("/"),
        "http://localhost:5174",
        "http://127.0.0.1:5174",
    ])),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],

)
app.add_middleware(
   
    SecurityMiddleware,
)


# ============================================================
# EXCEPTION HANDLERS
# ============================================================

register_exception_handlers(app)


# ============================================================
# DATABASE STARTUP
# ============================================================

@app.on_event("startup")
def startup():

    # DEVELOPMENT ONLY:
    # Deletes all existing tables/data and recreates them.
    #reset_database()

    
    create_tables()
    start_ai_scheduler()

    print("✅ Database initialized successfully.")


@app.on_event("shutdown")
def shutdown():
    stop_ai_scheduler()


# ============================================================
# HEALTH CHECK
# ============================================================

@app.get("/health")
def health():
    return {
        "success": True,
        "message": "SMEGROW API is running",
        "data": None,
        "error": None,
    }


# ============================================================
# MEDIA
# ============================================================

app.mount("/media", StaticFiles(directory=str(ensure_media_root())), name="media")

# ============================================================
# REGISTER ALL API ROUTES
# ============================================================

app.include_router(
    api_router,
    prefix="/api"
)

# Public customer-facing digital invoice/review routes.
app.include_router(public_invoice_router)
app.include_router(public_business_invitation_router)
app.include_router(public_business_types_router)

# Internal service-to-service API for the separate ML process.
app.include_router(ml_data_router)
