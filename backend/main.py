from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.exception_handlers import register_exception_handlers
from app.core.init_db import create_tables

 
app = FastAPI(
    title="SMEGROW API",
    version="1.0.0",
)

# Allow the simple local frontend (for example http://127.0.0.1:5500)
# to call this backend during development.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_exception_handlers(app)


@app.on_event("startup")
def startup():
    create_tables()
    print("✅ Database tables created successfully.")


@app.get("/health")
def health():
    return {
        "success": True,
        "message": "SMEGROW API is running",
        "data": None,
        "error": None,
    }

 