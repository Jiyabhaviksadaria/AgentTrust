"""FastAPI authentication dependency.

Mechanism: shared API key supplied as an HTTP header ``X-API-Key``.

Rationale
---------
The existing codebase has an empty ``auth_service.py``, an empty
``schemas/auth.py``, and a ``UserModel`` with password-hash fields — none of
which have any implementation.  Wiring a full JWT user-login flow onto stubs
would introduce more risk than it removes for a controlled/single-operator
deployment.  A configurable API-key header is therefore the appropriate first
step: it is simple, testable, stateless, and can be replaced with JWT bearer
tokens later without changing the route signatures (just swap the dependency).

Usage
-----
    from backend.app.api.auth import require_api_key

    @router.get("/protected", dependencies=[Depends(require_api_key)])
    def my_route(): ...

Public endpoints (e.g. /health, root /) do NOT use this dependency.

Environment variables
---------------------
``API_KEY``
    Required in production.  Must be a strong random string (≥ 32 chars).
    May be empty in development; when empty, authentication is bypassed with
    a warning logged on every request.

Security limitations
--------------------
* Single shared key — no per-user identity or authorisation.
* The key travels in a request header; HTTPS is required in production to
  prevent interception.
* No key rotation or revocation mechanism beyond redeployment.
* The ``UserModel`` / JWT infrastructure in the repo is unused; a
  multi-user auth system should be built on top of that foundation later.
"""

from fastapi import Depends, HTTPException, Security, status
from fastapi.security import APIKeyHeader
from backend.app.core.config import settings
from backend.app.core.logging import logger

_API_KEY_HEADER = APIKeyHeader(name="X-API-Key", auto_error=False)

_DEV_BYPASS_WARNED = False  # log the bypass warning once per process


def require_api_key(api_key: str = Security(_API_KEY_HEADER)) -> None:
    """FastAPI dependency that enforces API-key authentication.

    - Returns ``None`` (no error) when the key is valid.
    - Raises HTTP 401 when the key is missing or wrong.
    - Bypasses the check in development when ``API_KEY`` is empty, but
      logs a one-time warning so the behaviour is visible.
    """
    global _DEV_BYPASS_WARNED

    configured_key = settings.API_KEY

    # Development bypass: API_KEY not configured.
    if not configured_key:
        if not _DEV_BYPASS_WARNED:
            logger.warning(
                "API authentication is DISABLED because API_KEY is not set. "
                "Set API_KEY in your environment before deploying to production."
            )
            _DEV_BYPASS_WARNED = True
        return  # allow request through

    # Constant-time comparison to resist timing attacks.
    import hmac
    if not api_key or not hmac.compare_digest(
        api_key.encode("utf-8"), configured_key.encode("utf-8")
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key.",
            headers={"WWW-Authenticate": "ApiKey"},
        )
