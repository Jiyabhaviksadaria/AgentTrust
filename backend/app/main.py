import sys
import os
import datetime

# Import python import hook for hyphenated package directories
import sys_import_patch  # noqa: F401

from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from backend.app.core.config import settings
from backend.app.core.logging import setup_logging, logger
from backend.app.db.database import engine, Base, ensure_schema_updated
from backend.app.api.routes import health, agents, evaluations, benchmarks, reports
from backend.app.api.routes.github_routes import router as github_router
from backend.app.api.auth import require_api_key

# Setup logging
setup_logging()

# Fail fast in production when secrets are missing or are known dev defaults.
# This runs at import time so the application never silently starts insecure.
settings.validate_production_secrets()

# Auto-create SQLite / Postgres DB tables on application startup
Base.metadata.create_all(bind=engine)
ensure_schema_updated(engine)

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="AgentTrust — AI Agent Security, Trust & Risk Assessment Platform",
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
)

# CORS
# ----
# In development CORS_ORIGINS defaults to localhost:3000/3001.
# In production set CORS_ORIGINS to the actual frontend origin(s).
# NOTE: allow_origins=["*"] with allow_credentials=True is rejected by
# browsers; we use an explicit allowlist instead.
cors_origins = settings.get_cors_origins()
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Public endpoints — no authentication required.
app.include_router(health.router, prefix=settings.API_V1_STR)

# GitHub Agent Scanner — public endpoints for repository connection and analysis
app.include_router(github_router, prefix=settings.API_V1_STR)

# Protected endpoints — require a valid API key.
_auth_dep = [Depends(require_api_key)]
app.include_router(agents.router, prefix=settings.API_V1_STR, dependencies=_auth_dep)
app.include_router(evaluations.router, prefix=settings.API_V1_STR, dependencies=_auth_dep)
app.include_router(benchmarks.router, prefix=settings.API_V1_STR, dependencies=_auth_dep)
app.include_router(reports.router, prefix=settings.API_V1_STR, dependencies=_auth_dep)


@app.get("/")
def root():
    """Root endpoint — public, no authentication required."""
    return {
        "message": "Welcome to AgentTrust API",
        "docs": "/docs",
        "health": f"{settings.API_V1_STR}/health/",
    }


# Public health endpoint at root path for load balancers / monitoring
# that expect /health (without the /api/v1 prefix).
@app.get("/health", tags=["Health"])
def health_root():
    """Health check at root path — public, no authentication required."""
    return {
        "status": "healthy",
        "service": "AgentTrust Backend API",
        "version": "1.0.0"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.app.main:app", host="0.0.0.0", port=8000, reload=True)