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

    # Database Backend Selection: sqlite | postgresql
    DB_BACKEND: str = Field(
        default="sqlite",
        description="Active database backend: sqlite or postgresql",
    )

    # SQLite Database Configuration (V1 fallback & regression testing)
    DATABASE_URL: str = Field(
        default=f"sqlite+aiosqlite:///{BACKEND_DIR / 'aurora.db'}",
        description="SQLAlchemy SQLite Database URL"
    )

    # PostgreSQL Configuration (AURORA V2)
    POSTGRES_HOST: str = Field(default="127.0.0.1")
    POSTGRES_PORT: int = Field(default=5432)
    POSTGRES_DB: str = Field(default="aurora")
    POSTGRES_USER: str = Field(default="aurora_owner")
    POSTGRES_PASSWORD: str = Field(default="aurora_owner_dev")
    POSTGRES_MIGRATOR_USER: str = Field(default="aurora_migrator")
    POSTGRES_MIGRATOR_PASSWORD: str = Field(default="aurora_migrator_dev")
    POSTGRES_INGESTOR_USER: str = Field(default="aurora_ingestor")
    POSTGRES_INGESTOR_PASSWORD: str = Field(default="aurora_ingestor_dev")
    POSTGRES_ANALYTICS_USER: str = Field(default="aurora_analytics")
    POSTGRES_ANALYTICS_PASSWORD: str = Field(default="aurora_analytics_dev")
    POSTGRES_APP_USER: str = Field(default="aurora_app")
    POSTGRES_APP_PASSWORD: str = Field(default="aurora_app_dev")
    POSTGRES_DATABASE_URL: str | None = Field(default=None)
    POSTGRES_APP_DATABASE_URL: str | None = Field(default=None)
    POSTGRES_ANALYTICS_URL: str | None = Field(default=None)
    POSTGRES_POOL_SIZE: int = Field(default=5)
    POSTGRES_MAX_OVERFLOW: int = Field(default=10)
    POSTGRES_CONNECT_TIMEOUT_S: int = Field(default=10)
    POSTGRES_STATEMENT_TIMEOUT_MS: int = Field(default=15000)

    @property
    def active_dialect(self) -> str:
        val = (self.DB_BACKEND or "sqlite").strip().lower()
        return "postgresql" if val in ("postgres", "postgresql") else "sqlite"

    @property
    def postgres_owner_dsn(self) -> str:
        if self.POSTGRES_DATABASE_URL:
            return self.POSTGRES_DATABASE_URL
        return (
            f"postgresql+psycopg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    @property
    def postgres_migrator_dsn(self) -> str:
        if self.POSTGRES_DATABASE_URL:
            return self.POSTGRES_DATABASE_URL
        return (
            f"postgresql+psycopg://{self.POSTGRES_MIGRATOR_USER}:{self.POSTGRES_MIGRATOR_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    @property
    def postgres_app_dsn(self) -> str:
        if self.POSTGRES_APP_DATABASE_URL:
            return self.POSTGRES_APP_DATABASE_URL
        return (
            f"postgresql+psycopg://{self.POSTGRES_APP_USER}:{self.POSTGRES_APP_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    @property
    def postgres_ingestor_dsn(self) -> str:
        return (
            f"postgresql+psycopg://{self.POSTGRES_INGESTOR_USER}:{self.POSTGRES_INGESTOR_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    @property
    def postgres_analytics_dsn(self) -> str:
        if self.POSTGRES_ANALYTICS_URL:
            return self.POSTGRES_ANALYTICS_URL
        return (
            f"postgresql+psycopg://{self.POSTGRES_ANALYTICS_USER}:{self.POSTGRES_ANALYTICS_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    @property
    def active_async_dsn(self) -> str:
        if self.active_dialect == "postgresql":
            return self.postgres_app_dsn
        return self.DATABASE_URL

    # Gemini API Configuration (Backend-only, never exposed to client)
    GEMINI_API_KEY: str | None = Field(
        default=None,
        description="Google Gemini API Key for autonomous LLM reasoning"
    )
    GEMINI_MODEL: str = Field(
        default="gemini-3.5-flash-lite",
        description="Gemini Model Identifier"
    )
    GEMINI_MAX_RETRIES: int = Field(default=3, description="Max transient retry attempts for Gemini calls")
    GEMINI_TIMEOUT_S: float = Field(default=20.0, description="Per-call timeout in seconds for Gemini API")
    GEMINI_BASE_BACKOFF_S: float = Field(default=1.0, description="Base exponential backoff in seconds")
    GEMINI_MIN_REQUEST_INTERVAL_S: float = Field(default=0.0, description="Optional pacing interval between Gemini calls")
    GEMINI_MAX_CONCURRENCY: int = Field(default=2, description="Max concurrent Gemini requests")

    # Authentication, RBAC & Rate Limiting (AURORA V2 Phase 3)
    AUTH_SECRET_KEY: str = Field(
        default="aurora-local-dev-ephemeral-signing-key-2026-change-me",
        description="JWT HS256 signing secret (override via AUTH_SECRET_KEY env var)",
    )
    AUTH_ALGORITHM: str = Field(default="HS256", description="Explicitly allowed JWT algorithm")
    AUTH_ISSUER: str = Field(default="aurora-v2-auth")
    AUTH_AUDIENCE: str = Field(default="aurora-v2-api")
    AUTH_ACCESS_TOKEN_TTL_MINUTES: int = Field(default=60)
    AUTH_POLICY_VERSION: str = Field(default="3.0.0")
    MCP_PLAN_TTL_SECONDS: int = Field(default=600)
    RATE_LIMIT_LOGIN_PER_MIN: int = Field(default=10)
    RATE_LIMIT_REGISTER_PER_MIN: int = Field(default=5)
    RATE_LIMIT_RECOVERY_PER_MIN: int = Field(default=5)
    RATE_LIMIT_OAUTH_PER_MIN: int = Field(default=20)
    RATE_LIMIT_INVITATIONS_PER_MIN: int = Field(default=20)
    RATE_LIMIT_INVESTIGATIONS_PER_MIN: int = Field(default=20)
    RATE_LIMIT_MCP_PER_MIN: int = Field(default=60)

    # Authentication Gateway, Registration & Email Delivery
    AUTH_ALLOW_PUBLIC_REGISTRATION: bool = Field(default=False)
    AUTH_ALLOW_SELF_SERVICE_WORKSPACE: bool = Field(default=False)
    AUTH_FRONTEND_BASE_URL: str = Field(default="http://127.0.0.1:5173")
    SMTP_HOST: str | None = Field(default=None)
    SMTP_PORT: int = Field(default=587)
    SMTP_USERNAME: str | None = Field(default=None)
    SMTP_PASSWORD: str | None = Field(default=None)
    SMTP_FROM_EMAIL: str = Field(default="no-reply@aurora.local")
    SMTP_USE_TLS: bool = Field(default=True)

    # Google OAuth 2.0 / OIDC
    GOOGLE_CLIENT_ID: str | None = Field(default=None)
    GOOGLE_CLIENT_SECRET: str | None = Field(default=None)
    GOOGLE_REDIRECT_URI: str = Field(default="http://127.0.0.1:8000/api/v1/auth/oauth/google/callback")

    # Sign in with Apple
    APPLE_SERVICES_ID: str | None = Field(default=None)
    APPLE_TEAM_ID: str | None = Field(default=None)
    APPLE_KEY_ID: str | None = Field(default=None)
    APPLE_PRIVATE_KEY_PEM: str | None = Field(default=None)
    APPLE_REDIRECT_URI: str = Field(default="http://127.0.0.1:8000/api/v1/auth/oauth/apple/callback")

    # LLMOps & Langfuse Observability (AURORA V2 Phase 4)
    LANGFUSE_ENABLED: bool = Field(default=False)
    LANGFUSE_PUBLIC_KEY: str | None = Field(default=None)
    LANGFUSE_SECRET_KEY: str | None = Field(default=None)
    LANGFUSE_HOST: str = Field(default="https://cloud.langfuse.com")
    TELEMETRY_CAPTURE_CONTENT: bool = Field(default=False)
    PROMPT_VERSION: str = Field(default="sql_agent_v2.1")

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

    def validate_production_safety(self) -> None:
        """
        Reject insecure defaults when ENVIRONMENT is 'production' or 'staging'.
        """
        env = (self.ENVIRONMENT or "development").strip().lower()
        if env not in ("production", "staging"):
            return
        errors: List[str] = []
        if "change-me" in self.AUTH_SECRET_KEY or len(self.AUTH_SECRET_KEY.strip()) < 32:
            errors.append("AUTH_SECRET_KEY must be a non-default secret >= 32 characters in production/staging.")
        if self.DEBUG:
            errors.append("DEBUG must be false in production/staging.")
        if "*" in self.cors_origins:
            errors.append("Wildcard CORS origin '*' is forbidden in production/staging.")
        if self.active_dialect == "postgresql":
            insecure_pws = {
                "aurora_owner_dev",
                "aurora_migrator_dev",
                "aurora_app_dev",
                "aurora_analytics_dev",
                "aurora_ingestor_dev",
            }
            privileged_users = {"aurora_owner", "aurora_bootstrap", "postgres"}
            if self.POSTGRES_APP_USER.strip().lower() in privileged_users:
                errors.append("Runtime metadata role (POSTGRES_APP_USER) must not be a superuser/bootstrap role.")
            if self.POSTGRES_ANALYTICS_USER.strip().lower() in privileged_users:
                errors.append("Runtime analytics role (POSTGRES_ANALYTICS_USER) must not be a superuser/bootstrap role.")
            if (
                self.POSTGRES_APP_PASSWORD in insecure_pws
                or self.POSTGRES_ANALYTICS_PASSWORD in insecure_pws
            ):
                errors.append("Default development PostgreSQL passwords are forbidden in production/staging.")
        if not self.is_gemini_configured:
            errors.append("GEMINI_API_KEY must be configured in production/staging.")

        # Reject partially configured external auth providers
        google_vals = [bool((self.GOOGLE_CLIENT_ID or "").strip()), bool((self.GOOGLE_CLIENT_SECRET or "").strip())]
        if any(google_vals) and not all(google_vals):
            errors.append("Partial Google OAuth configuration: both GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET are required.")

        apple_vals = [
            bool((self.APPLE_SERVICES_ID or "").strip()),
            bool((self.APPLE_TEAM_ID or "").strip()),
            bool((self.APPLE_KEY_ID or "").strip()),
            bool((self.APPLE_PRIVATE_KEY_PEM or "").strip()),
        ]
        if any(apple_vals) and not all(apple_vals):
            errors.append(
                "Partial Apple Sign-In configuration: APPLE_SERVICES_ID, APPLE_TEAM_ID, APPLE_KEY_ID, and APPLE_PRIVATE_KEY_PEM are all required."
            )

        if (bool((self.SMTP_USERNAME or "").strip()) or bool((self.SMTP_PASSWORD or "").strip())) and not (self.SMTP_HOST or "").strip():
            errors.append("Partial SMTP configuration: SMTP_HOST is required when SMTP credentials are set.")

        if errors:
            raise RuntimeError("Insecure production/staging configuration rejected: " + " | ".join(errors))


@lru_cache()
def get_settings() -> Settings:
    """Return cached application settings singleton."""
    return Settings()
