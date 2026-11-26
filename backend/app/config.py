from functools import lru_cache
from pathlib import Path
from typing import List, Union
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Base directory for the backend (app parent directory)
BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """
    AURORA Application Settings.
    Loaded from environment variables or .env file.
    """
    PROJECT_NAME: str = "AURORA"
    VERSION: str = "0.1.0"
    DESCRIPTION: str = "Autonomous Understanding, Reasoning, Observation and Reliable Analytics"
    API_V1_STR: str = "/api/v1"
    ENVIRONMENT: str = Field(default="development", description="Runtime environment: development | production")
    DEBUG: bool = Field(default=True, description="Debug mode")

    # CORS settings
    BACKEND_CORS_ORIGINS: Union[List[str], str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ]

    @property
    def cors_origins(self) -> List[str]:
        if isinstance(self.BACKEND_CORS_ORIGINS, list):
            return self.BACKEND_CORS_ORIGINS
        if isinstance(self.BACKEND_CORS_ORIGINS, str):
            val = self.BACKEND_CORS_ORIGINS.strip()
            if val.startswith("[") and val.endswith("]"):
                import json
                try:
                    return json.loads(val)
                except Exception:
                    pass
            return [i.strip() for i in val.split(",") if i.strip()]
        return ["*"]

    # Database Configuration (SQLite initially, async via aiosqlite)
    DATABASE_URL: str = Field(
        default=f"sqlite+aiosqlite:///{BACKEND_DIR / 'aurora.db'}",
        description="SQLAlchemy Database URL"
    )

    # Gemini API Configuration (Backend-only, never exposed to client)
    GEMINI_API_KEY: str | None = Field(
        default=None,
        description="Google Gemini API Key for autonomous LLM reasoning"
    )
    GEMINI_MODEL: str = Field(
        default="gemini-3.5-flash-lite",
        description="Gemini Model Identifier"
    )

    # Data paths
    DATA_DIR: Path = Field(
        default=BACKEND_DIR / "data" / "olist",
        description="Path to Olist e-commerce datasets"
    )

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore"
    )

    @property
    def is_gemini_configured(self) -> bool:
        """Verify whether a real non-empty Gemini API key is present."""
        return bool(self.GEMINI_API_KEY and len(self.GEMINI_API_KEY.strip()) > 10 and not self.GEMINI_API_KEY.startswith("your_"))


@lru_cache()
def get_settings() -> Settings:
    """Return cached application settings singleton."""
    return Settings()
