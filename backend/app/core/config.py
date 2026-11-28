import os
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List, Optional

# Known development-default values that are never acceptable in production.
_DEV_SECRET_SENTINEL = {
    "super-secret-key-agenttrust-dev-change-in-prod-32bytes!",
    "super-secret-key-agenttrust-dev-change-in-prod!",
    "encryption-secret-key-agenttrust!",
    "changeme",
    "secret",
    "",
}


class Settings(BaseSettings):
    PROJECT_NAME: str = "AgentTrust"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"

    # Database
    # Uses Neon PostgreSQL when DATABASE_URL is set via environment variable.
    # Override with: DATABASE_URL="postgresql://...from Neon..."
    DATABASE_URL: str = os.environ.get(
        "DATABASE_URL", "sqlite:///./agenttrust.db"
    )

    # ------------------------------------------------------------------ #
    # Security                                                             #
    # ------------------------------------------------------------------ #
    # SECRET_KEY: used for internal token signing if needed in future.
    # Must be overridden in production via environment variable.
    SECRET_KEY: str = "super-secret-key-agenttrust-dev-change-in-prod-32bytes!"

    # ENCRYPTION_KEY: reserved for at-rest encryption.
    ENCRYPTION_KEY: str = "encryption-secret-key-agenttrust!"

    # API_KEY: the shared secret that all API clients must present.
    # Set via environment variable API_KEY.
    # In production this MUST be set to a strong random value.
    # An empty string or known dev-default disables protection in dev mode
    # but causes a startup failure when ENVIRONMENT=production.
    API_KEY: str = ""

    # ENVIRONMENT: "development" (default) or "production".
    # In production mode the application fails fast when secrets are weak.
    ENVIRONMENT: str = "development"

    # ------------------------------------------------------------------ #
    # Provider credentials                                               #
    # ------------------------------------------------------------------ #
    # Provider API keys are read exclusively from environment variables and
    # are never stored in the database or returned through API responses.
    # Each provider adapter reads its own key at connect/execute time.
    OPENAI_API_KEY: Optional[str] = None
    GEMINI_API_KEY: Optional[str] = None

    # ------------------------------------------------------------------ #
    # CORS                                                               #
    # ------------------------------------------------------------------ #
    # Comma-separated list of allowed origins.
    # Defaults to localhost for development.
    # Override with CORS_ORIGINS in production, e.g.:
    #   CORS_ORIGINS="https://app.example.com,https://www.example.com"
    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:3001"

    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days

    model_config = SettingsConfigDict(
        case_sensitive=True,
        env_file=".env",
        env_file_encoding="utf-8",
    )

    def get_cors_origins(self) -> List[str]:
        """Return CORS origins as a list, stripping whitespace."""
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    def is_production(self) -> bool:
        return self.ENVIRONMENT.lower() == "production"

    def validate_production_secrets(self) -> None:
        """Raise RuntimeError if production is started with weak/default secrets.

        Called at application startup (see main.py).  Keeps secrets out of
        exception messages — reports only which variable is weak, not its value.
        """
        if not self.is_production():
            return
        problems: List[str] = []

        if not self.API_KEY or self.API_KEY in _DEV_SECRET_SENTINEL:
            problems.append("API_KEY is missing or set to a known development default.")

        if self.SECRET_KEY in _DEV_SECRET_SENTINEL:
            problems.append("SECRET_KEY is set to a known development default.")

        if self.ENCRYPTION_KEY in _DEV_SECRET_SENTINEL:
            problems.append("ENCRYPTION_KEY is set to a known development default.")

        if problems:
            raise RuntimeError(
                "Production startup blocked due to insecure configuration:\n"
                + "\n".join(f"  - {p}" for p in problems)
            )


settings = Settings()
