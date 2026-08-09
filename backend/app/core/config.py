import os
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    PROJECT_NAME: str = "AgentTrust"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"

    # Database
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./agenttrust.db")

    # Security
    SECRET_KEY: str = os.getenv("SECRET_KEY", "super-secret-key-agenttrust-dev-change-in-prod-32bytes!")
    ENCRYPTION_KEY: str = os.getenv("ENCRYPTION_KEY", "encryption-secret-key-agenttrust!")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days

    class Config:
        case_sensitive = True


settings = Settings()
