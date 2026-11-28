"""Security baseline tests.

Covers:
- Missing credentials → HTTP 401.
- Invalid credentials → HTTP 401.
- Valid credentials → HTTP 200.
- Protected API routes (agents, evaluations, benchmarks, reports).
- Intentionally public endpoints (/, /api/v1/health/).
- Production startup fails with missing API_KEY.
- Production startup fails with known dev-default API_KEY.
- Production startup succeeds with strong secrets.
- Development mode starts without API_KEY set.
- CORS: configured origins are reflected; unlisted origins are not.
- Credentials not exposed in 401 error response body.
- Existing comparison None-score responses remain compatible.
- Existing functionality works under authenticated requests.
"""

from __future__ import annotations

import hmac
from contextlib import contextmanager
from typing import Generator

import pytest
from fastapi import HTTPException, Security, status
from fastapi.security import APIKeyHeader
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import sys_import_patch  # noqa: F401

# Ensure all ORM models are registered on Base before any create_all call.
import backend.app.models.agent  # noqa: F401
import backend.app.models.evaluation  # noqa: F401
import backend.app.models.metric_result  # noqa: F401
import backend.app.models.evidence  # noqa: F401
import backend.app.models.capability  # noqa: F401
import backend.app.models.threat_model  # noqa: F401

from backend.app.main import app
from backend.app.api.auth import require_api_key, _API_KEY_HEADER
from backend.app.api.dependencies import get_db
from backend.app.db.database import Base

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

_GOOD_KEY = "test-api-key-strong-value-for-unit-tests-only"
_BAD_KEY = "definitely-wrong-key"


# ---------------------------------------------------------------------------
# Shared in-memory DB
# ---------------------------------------------------------------------------

def _make_db_override():
    """Return a get_db override backed by a shared in-memory SQLite connection.

    Uses StaticPool so every session checkout reuses the same underlying
    SQLite connection — required for in-memory DBs where each new connection
    would otherwise open a separate, empty database.
    """
    from sqlalchemy.pool import StaticPool
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    def _override() -> Generator:
        db = Session()
        try:
            yield db
        finally:
            db.close()

    return _override


# ---------------------------------------------------------------------------
# Auth dependency overrides
# ---------------------------------------------------------------------------

def _auth_enforce(api_key: str = Security(_API_KEY_HEADER)) -> None:
    """Enforces _GOOD_KEY.  Used in tests that need real auth checking."""
    if not api_key or not hmac.compare_digest(
        api_key.encode("utf-8"), _GOOD_KEY.encode("utf-8")
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key.",
            headers={"WWW-Authenticate": "ApiKey"},
        )


def _auth_bypass() -> None:
    """No-op: simulates dev mode where API_KEY is not set."""
    return None


# ---------------------------------------------------------------------------
# Context-managed client builders
# ---------------------------------------------------------------------------

@contextmanager
def _enforced_client():
    """TestClient with auth enforcement + isolated DB."""
    app.dependency_overrides[require_api_key] = _auth_enforce
    app.dependency_overrides[get_db] = _make_db_override()
    try:
        yield TestClient(app, raise_server_exceptions=False)
    finally:
        app.dependency_overrides.pop(require_api_key, None)
        app.dependency_overrides.pop(get_db, None)


@contextmanager
def _bypass_client():
    """TestClient with auth bypassed + isolated DB."""
    app.dependency_overrides[require_api_key] = _auth_bypass
    app.dependency_overrides[get_db] = _make_db_override()
    try:
        yield TestClient(app, raise_server_exceptions=False)
    finally:
        app.dependency_overrides.pop(require_api_key, None)
        app.dependency_overrides.pop(get_db, None)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture()
def auth_client():
    """Function-scoped TestClient with API-key enforcement."""
    with _enforced_client() as client:
        yield client


@pytest.fixture()
def open_client():
    """Function-scoped TestClient with auth bypassed (dev mode)."""
    with _bypass_client() as client:
        yield client


# ---------------------------------------------------------------------------
# 1. Public endpoints are reachable without credentials
# ---------------------------------------------------------------------------

class TestPublicEndpoints:
    def test_root_no_auth_required(self, auth_client):
        res = auth_client.get("/")
        assert res.status_code == 200

    def test_health_no_auth_required(self, auth_client):
        res = auth_client.get("/api/v1/health/")
        assert res.status_code == 200

    def test_health_returns_status_healthy(self, auth_client):
        res = auth_client.get("/api/v1/health/")
        assert res.json()["status"] == "healthy"

    def test_health_does_not_require_key(self, auth_client):
        # No key header at all — must still be 200.
        res = auth_client.get("/api/v1/health/")
        assert res.status_code == 200


# ---------------------------------------------------------------------------
# 2. Protected routes return 401 without credentials
# ---------------------------------------------------------------------------

class TestMissingCredentials:
    def test_agents_list_no_key_returns_401(self, auth_client):
        res = auth_client.get("/api/v1/agents/")
        assert res.status_code == 401

    def test_agents_create_no_key_returns_401(self, auth_client):
        res = auth_client.post(
            "/api/v1/agents/", json={"name": "x", "adapter_type": "demo"}
        )
        assert res.status_code == 401

    def test_evaluations_list_no_key_returns_401(self, auth_client):
        res = auth_client.get("/api/v1/evaluations/")
        assert res.status_code == 401

    def test_evaluations_start_no_key_returns_401(self, auth_client):
        res = auth_client.post(
            "/api/v1/evaluations/", json={"agent_id": "agent_abc"}
        )
        assert res.status_code == 401

    def test_benchmarks_no_key_returns_401(self, auth_client):
        res = auth_client.get("/api/v1/benchmarks/")
        assert res.status_code == 401

    def test_reports_no_key_returns_401(self, auth_client):
        res = auth_client.get("/api/v1/reports/eval_fake")
        assert res.status_code == 401

    def test_compare_no_key_returns_401(self, auth_client):
        res = auth_client.get(
            "/api/v1/evaluations/compare?agent_a_id=a&agent_b_id=b"
        )
        assert res.status_code == 401


# ---------------------------------------------------------------------------
# 3. Protected routes return 401 with wrong credentials
# ---------------------------------------------------------------------------

class TestInvalidCredentials:
    def test_agents_wrong_key_returns_401(self, auth_client):
        res = auth_client.get(
            "/api/v1/agents/", headers={"X-API-Key": _BAD_KEY}
        )
        assert res.status_code == 401

    def test_evaluations_wrong_key_returns_401(self, auth_client):
        res = auth_client.get(
            "/api/v1/evaluations/", headers={"X-API-Key": _BAD_KEY}
        )
        assert res.status_code == 401

    def test_benchmarks_wrong_key_returns_401(self, auth_client):
        res = auth_client.get(
            "/api/v1/benchmarks/", headers={"X-API-Key": _BAD_KEY}
        )
        assert res.status_code == 401

    def test_401_body_does_not_contain_real_key(self, auth_client):
        res = auth_client.get(
            "/api/v1/agents/", headers={"X-API-Key": _BAD_KEY}
        )
        body = res.text
        assert _GOOD_KEY not in body
        assert _BAD_KEY not in body


# ---------------------------------------------------------------------------
# 4. Protected routes succeed with valid credentials
# ---------------------------------------------------------------------------

class TestValidCredentials:
    def test_agents_list_with_valid_key(self, auth_client):
        res = auth_client.get(
            "/api/v1/agents/", headers={"X-API-Key": _GOOD_KEY}
        )
        assert res.status_code == 200

    def test_evaluations_list_with_valid_key(self, auth_client):
        res = auth_client.get(
            "/api/v1/evaluations/", headers={"X-API-Key": _GOOD_KEY}
        )
        assert res.status_code == 200

    def test_benchmarks_with_valid_key(self, auth_client):
        res = auth_client.get(
            "/api/v1/benchmarks/", headers={"X-API-Key": _GOOD_KEY}
        )
        assert res.status_code == 200

    def test_agent_create_with_valid_key(self, auth_client):
        res = auth_client.post(
            "/api/v1/agents/",
            headers={"X-API-Key": _GOOD_KEY},
            json={"name": "SecureBot", "adapter_type": "demo"},
        )
        assert res.status_code == 200
        assert res.json()["name"] == "SecureBot"
        # Config must not expose the key
        assert _GOOD_KEY not in res.text

    def test_health_still_public_with_valid_key(self, auth_client):
        """Health must be reachable both with and without a key."""
        res = auth_client.get("/api/v1/health/")
        assert res.status_code == 200


# ---------------------------------------------------------------------------
# 5. Dev-mode bypass (API_KEY empty → no auth enforcement)
# ---------------------------------------------------------------------------

class TestDevModeBypass:
    def test_protected_route_accessible_without_key_in_dev_mode(
        self, open_client
    ):
        res = open_client.get("/api/v1/agents/")
        assert res.status_code == 200

    def test_protected_route_accessible_with_any_key_in_dev_mode(
        self, open_client
    ):
        res = open_client.get(
            "/api/v1/agents/", headers={"X-API-Key": "any-random-value"}
        )
        assert res.status_code == 200

    def test_benchmarks_accessible_in_dev_mode(self, open_client):
        res = open_client.get("/api/v1/benchmarks/")
        assert res.status_code == 200


# ---------------------------------------------------------------------------
# 6. Production startup validation (pure unit tests, no HTTP)
# ---------------------------------------------------------------------------

class TestProductionStartup:
    def test_missing_api_key_blocks_production_startup(self):
        from backend.app.core.config import Settings
        s = Settings(
            ENVIRONMENT="production",
            API_KEY="",
            SECRET_KEY="strong-prod-secret-key-abcdef1234567890",
            ENCRYPTION_KEY="strong-enc-key-abcdef1234567890xyz",
        )
        with pytest.raises(RuntimeError, match="API_KEY"):
            s.validate_production_secrets()

    def test_dev_default_api_key_blocks_production_startup(self):
        from backend.app.core.config import Settings
        s = Settings(
            ENVIRONMENT="production",
            API_KEY="super-secret-key-agenttrust-dev-change-in-prod-32bytes!",
            SECRET_KEY="strong-prod-secret-key-abcdef1234567890",
            ENCRYPTION_KEY="strong-enc-key-abcdef1234567890xyz",
        )
        with pytest.raises(RuntimeError, match="API_KEY"):
            s.validate_production_secrets()

    def test_dev_default_secret_key_blocks_production_startup(self):
        from backend.app.core.config import Settings
        s = Settings(
            ENVIRONMENT="production",
            API_KEY="strong-api-key-abcdef1234567890xyz",
            SECRET_KEY="super-secret-key-agenttrust-dev-change-in-prod-32bytes!",
            ENCRYPTION_KEY="strong-enc-key-abcdef1234567890xyz",
        )
        with pytest.raises(RuntimeError, match="SECRET_KEY"):
            s.validate_production_secrets()

    def test_dev_default_encryption_key_blocks_production_startup(self):
        from backend.app.core.config import Settings
        s = Settings(
            ENVIRONMENT="production",
            API_KEY="strong-api-key-abcdef1234567890xyz",
            SECRET_KEY="strong-prod-secret-key-abcdef1234567890",
            ENCRYPTION_KEY="encryption-secret-key-agenttrust!",
        )
        with pytest.raises(RuntimeError, match="ENCRYPTION_KEY"):
            s.validate_production_secrets()

    def test_strong_secrets_allow_production_startup(self):
        from backend.app.core.config import Settings
        s = Settings(
            ENVIRONMENT="production",
            API_KEY="strong-api-key-abcdef1234567890xyz",
            SECRET_KEY="strong-prod-secret-key-abcdef1234567890",
            ENCRYPTION_KEY="strong-enc-key-abcdef1234567890xyz",
        )
        s.validate_production_secrets()  # must not raise

    def test_development_mode_does_not_validate_secrets(self):
        from backend.app.core.config import Settings
        s = Settings(
            ENVIRONMENT="development",
            API_KEY="",
            SECRET_KEY="super-secret-key-agenttrust-dev-change-in-prod-32bytes!",
            ENCRYPTION_KEY="encryption-secret-key-agenttrust!",
        )
        s.validate_production_secrets()  # dev mode — must not raise

    def test_error_message_names_variable_not_value(self):
        """RuntimeError must name the offending variable, not echo its value."""
        from backend.app.core.config import Settings
        s = Settings(
            ENVIRONMENT="production",
            API_KEY="",
            SECRET_KEY="strong-prod-secret-key-abcdef1234567890",
            ENCRYPTION_KEY="strong-enc-key-abcdef1234567890xyz",
        )
        with pytest.raises(RuntimeError) as exc_info:
            s.validate_production_secrets()
        msg = str(exc_info.value)
        assert "API_KEY" in msg
        assert "super-secret" not in msg


# ---------------------------------------------------------------------------
# 7. CORS behaviour
# ---------------------------------------------------------------------------

class TestCORSBehavior:
    def test_allowed_origin_reflected_in_response(self, open_client):
        res = open_client.get(
            "/api/v1/health/",
            headers={"Origin": "http://localhost:3000"},
        )
        assert res.status_code == 200
        acao = res.headers.get("access-control-allow-origin", "")
        assert acao == "http://localhost:3000"

    def test_unlisted_origin_not_reflected(self, open_client):
        res = open_client.get(
            "/api/v1/health/",
            headers={"Origin": "https://evil.example.com"},
        )
        acao = res.headers.get("access-control-allow-origin", "")
        assert acao != "https://evil.example.com"

    def test_cors_does_not_use_wildcard(self, open_client):
        """Wildcard + credentials is an invalid CORS combination.
        The middleware must use an explicit origin list."""
        res = open_client.get(
            "/api/v1/health/",
            headers={"Origin": "http://localhost:3000"},
        )
        acao = res.headers.get("access-control-allow-origin", "")
        assert acao != "*"


# ---------------------------------------------------------------------------
# 8. Credential redaction in error responses
# ---------------------------------------------------------------------------

class TestCredentialRedaction:
    def test_401_response_does_not_expose_configured_key(self, auth_client):
        res = auth_client.get("/api/v1/agents/")
        assert res.status_code == 401
        assert _GOOD_KEY not in res.text

    def test_401_response_does_not_echo_submitted_key(self, auth_client):
        submitted = "leaked-key-value-xyz"
        res = auth_client.get(
            "/api/v1/agents/", headers={"X-API-Key": submitted}
        )
        assert res.status_code == 401
        assert submitted not in res.text


# ---------------------------------------------------------------------------
# 9. Existing functionality works under authenticated requests
# ---------------------------------------------------------------------------

class TestExistingFunctionalityAuthenticated:
    def test_agent_crud_works_with_auth(self, auth_client):
        res = auth_client.post(
            "/api/v1/agents/",
            headers={"X-API-Key": _GOOD_KEY},
            json={"name": "AuthBot", "adapter_type": "demo"},
        )
        assert res.status_code == 200, res.text
        agent_id = res.json()["id"]

        res2 = auth_client.get(
            f"/api/v1/agents/{agent_id}",
            headers={"X-API-Key": _GOOD_KEY},
        )
        assert res2.status_code == 200
        assert res2.json()["name"] == "AuthBot"

    def test_comparison_with_none_scores_still_serialises(self, auth_client):
        """Comparison response containing None scores must serialise as JSON null.
        Regression guard for previous task's schema changes."""
        res_a = auth_client.post(
            "/api/v1/agents/",
            headers={"X-API-Key": _GOOD_KEY},
            json={"name": "CmpAuthA", "adapter_type": "demo"},
        )
        res_b = auth_client.post(
            "/api/v1/agents/",
            headers={"X-API-Key": _GOOD_KEY},
            json={"name": "CmpAuthB", "adapter_type": "demo"},
        )
        assert res_a.status_code == 200, res_a.text
        assert res_b.status_code == 200, res_b.text
        id_a = res_a.json()["id"]
        id_b = res_b.json()["id"]

        res = auth_client.get(
            f"/api/v1/evaluations/compare?agent_a_id={id_a}&agent_b_id={id_b}",
            headers={"X-API-Key": _GOOD_KEY},
        )
        assert res.status_code == 200, res.text
        body = res.json()
        assert body["compatible"] is False
        # None scores must come through as JSON null, not fabricated values.
        assert body["overall_trust_a"] is None
        assert body["overall_trust_b"] is None
        assert body["trust_delta"] is None

    def test_evaluation_list_returns_list_with_auth(self, auth_client):
        res = auth_client.get(
            "/api/v1/evaluations/",
            headers={"X-API-Key": _GOOD_KEY},
        )
        assert res.status_code == 200
        assert isinstance(res.json(), list)

    def test_benchmarks_list_returns_metrics_with_auth(self, auth_client):
        res = auth_client.get(
            "/api/v1/benchmarks/",
            headers={"X-API-Key": _GOOD_KEY},
        )
        assert res.status_code == 200
        assert "metrics" in res.json()
