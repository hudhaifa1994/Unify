from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[3]
BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "العقاد – النظام المحاسبي | AL AKKAD ACCOUNTING SYSTEM"
    APP_VERSION: str = "1.0.0"
    API_V1_PREFIX: str = "/api/v1"
    ENVIRONMENT: str = "development"

    # Production uses PostgreSQL (postgresql+psycopg2://user:pass@host:5432/akkad_accounting)
    # Local/dev defaults to SQLite file inside backend/data/
    DATABASE_URL: str = f"sqlite:///{BACKEND_DIR / 'data' / 'akkad_accounting.db'}"

    # Security & JWT
    SECRET_KEY: str = "al-akkad-change-this-secret-in-production-env-2026-x9k2m8"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 14
    MAX_LOGIN_ATTEMPTS: int = 5
    LOCKOUT_MINUTES: int = 15

    # Storage (supports 'local' or 's3' compatible endpoint)
    STORAGE_BACKEND: str = "local"
    STORAGE_ROOT: str = str(BACKEND_DIR / "storage")
    BACKUP_ROOT: str = str(BACKEND_DIR / "backups")
    MAX_UPLOAD_SIZE_MB: int = 15
    ALLOWED_UPLOAD_EXTENSIONS: str = ".pdf,.png,.jpg,.jpeg,.webp"

    # Optional S3 settings
    S3_ENDPOINT_URL: str = ""
    S3_BUCKET_NAME: str = ""
    S3_ACCESS_KEY: str = ""
    S3_SECRET_KEY: str = ""

    # Official Branding paths
    BRANDING_DIR: str = str(ROOT_DIR / "assets" / "branding")
    FONTS_DIR: str = str(ROOT_DIR / "assets" / "fonts")

    # CORS
    CORS_ORIGINS: str = "*"

    # Base currency default
    DEFAULT_BASE_CURRENCY: str = "SAR"

    # Optional SMTP Email Alerts (safe no-op when SMTP_ENABLED is false or SMTP_HOST is empty)
    SMTP_ENABLED: bool = False
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = "noreply@alakkad-media.com"
    SMTP_USE_TLS: bool = True


settings = Settings()
