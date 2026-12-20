import json
import os
import secrets
from typing import List
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# In-memory fallback secret key generated per runtime if SECRET_KEY env var is not configured
_RUNTIME_FALLBACK_SECRET = secrets.token_hex(32)


class Settings(BaseSettings):
    ENVIRONMENT: str = "development"
    PROJECT_NAME: str = "AcademiaPro Institution Management"
    VERSION: str = "3.0.0"

    # Defaults to local SQLite async DB for immediate zero-config persistence;
    # set DATABASE_URL=postgresql+asyncpg://... in production for PostgreSQL.
    DATABASE_URL: str = "sqlite+aiosqlite:///./academiapro.db"

    SECRET_KEY: str = os.environ.get("SECRET_KEY") or _RUNTIME_FALLBACK_SECRET
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 120
    ALGORITHM: str = "HS256"

    # Optional initial SuperAdmin credentials from environment
    ADMIN_EMAIL: str = os.environ.get("ADMIN_EMAIL") or ""
    ADMIN_PASSWORD: str = os.environ.get("ADMIN_PASSWORD") or ""

    CORS_ORIGINS: List[str] = [
        "https://school-management-frontend-nu-dun.vercel.app"
        "http://127.0.0.1:3000",
        "http://localhost:5173",
    ]

    @field_validator("CORS_ORIGINS", mode="before")
    def assemble_cors_origins(cls, v):
        if isinstance(v, str):
            try:
                return json.loads(v)
            except Exception:
                return [i.strip() for i in v.split(",") if i.strip()]
        return v

    EMAIL_SERVICE_PROVIDER: str = "console"  # "brevo" | "resend" | "smtp" | "console"
    BREVO_API_KEY: str | None = None
    RESEND_API_KEY: str | None = None
    SMTP_HOST: str | None = None
    SMTP_PORT: int = 587
    SMTP_USER: str | None = None
    SMTP_PASSWORD: str | None = None
    SMTP_FROM_EMAIL: str = "no-reply@academiapro.edu"
    SMTP_FROM_NAME: str = "AcademiaPro Examination Board"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


settings = Settings()
