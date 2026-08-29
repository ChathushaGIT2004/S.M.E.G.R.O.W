from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = BACKEND_ROOT / ".env"


class Settings(BaseSettings):
    DATABASE_URL: str
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = ""
    SMTP_USE_TLS: bool = True
    SMTP_USE_SSL: bool = False
    SMTP_HOST: str = "smtp.gmail.com"

    # Public customer-facing application/API URLs.
    PUBLIC_APP_URL: str = "http://127.0.0.1:5173"
    PUBLIC_API_URL: str = "http://127.0.0.1:8000"
    ADMIN_APP_URL: str = "http://127.0.0.1:5174"
    SYSTEM_ADMIN_OTP_MINUTES: int = 10
    SYSTEM_ADMIN_DEV_OTP: bool = False
    SMEGROW_ML_URL: str = "http://127.0.0.1:8001"
    SMEGROW_ML_ADMIN_KEY: str = ""
    PUBLIC_INVOICE_LINK_DAYS: int = 120
    PUBLIC_INVITATION_LINK_DAYS: int = 7


    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
