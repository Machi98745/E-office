from functools import lru_cache
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    APP_NAME: str = "E-Office System API"
    APP_ENV: str = "development"
    API_V1_PREFIX: str = "/api/v1"

    # Supports both Local Docker PostgreSQL and Supabase Cloud PostgreSQL URI
    DATABASE_URL: str = "postgresql+psycopg://eoffice:eoffice_dev_pass@localhost:5432/eoffice"

    # JWT & Authentication
    JWT_SECRET_KEY: str = "change-me-to-a-long-random-secret-key-min-32-chars"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # CORS (comma-separated origins)
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3080"

    # File upload storage (PDF / PNG / JPG)
    UPLOAD_DIR: str = "./uploads"
    MAX_UPLOAD_SIZE_BYTES: int = 10 * 1024 * 1024

    # Optional Supabase Cloud configuration
    SUPABASE_URL: str | None = None
    SUPABASE_ANON_KEY: str | None = None
    SUPABASE_SERVICE_ROLE_KEY: str | None = None

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        if not isinstance(value, str):
            return value
        trimmed = value.strip()
        if trimmed.startswith("postgres://"):
            return "postgresql+psycopg://" + trimmed[len("postgres://") :]
        if trimmed.startswith("postgresql://"):
            return "postgresql+psycopg://" + trimmed[len("postgresql://") :]
        return trimmed

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
