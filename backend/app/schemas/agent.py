from pydantic import BaseModel, ConfigDict
from typing import Optional, Dict, Any, List

# Config keys that must never appear in API responses or logs.
# Matched case-insensitively against every key at every nesting level.
_SECRET_CONFIG_KEYS = frozenset({
    "api_key",
    "password",
    "secret",
    "token",
    "auth_token",
    "authorization",
    "client_secret",
    "private_key",
    "access_token",
    "refresh_token",
})

_REDACTED = "[REDACTED]"


def _redact_value(value: Any) -> Any:
    """Recursively redact secret keys from dicts and lists.

    - Dicts: any key whose lowercase form is in ``_SECRET_CONFIG_KEYS`` has its
      value replaced with ``'[REDACTED]'``; other values are recursed into.
    - Lists: each element is recursed into.
    - Scalars: returned unchanged.
    The original object is never mutated; new containers are returned.
    """
    if isinstance(value, dict):
        return {
            k: (_REDACTED if k.lower() in _SECRET_CONFIG_KEYS else _redact_value(v))
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [_redact_value(item) for item in value]
    return value


def _redact_config(config: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Return a deep-copy of config with all secret keys redacted at every level.

    Original dict is never mutated.  Returns ``None`` for ``None`` input.
    """
    if config is None:
        return None
    result = _redact_value(config)
    # _redact_value always returns a dict for dict input, but assert for type safety.
    assert isinstance(result, dict)
    return result


class AgentCreate(BaseModel):
    name: str
    description: Optional[str] = None
    adapter_type: str = "demo"  # rest, local, python, demo
    endpoint_url: Optional[str] = None
    framework: Optional[str] = "custom"
    config: Optional[Dict[str, Any]] = None
    vulnerability_profile: Optional[Dict[str, bool]] = None


class AgentResponse(BaseModel):
    id: str
    name: str
    description: Optional[str]
    adapter_type: str
    endpoint_url: Optional[str]
    framework: Optional[str]
    # Secrets are redacted; the raw config is never exposed in API responses.
    config: Optional[Dict[str, Any]]

    model_config = ConfigDict(from_attributes=True)

    @classmethod
    def from_orm_safe(cls, agent_model: Any) -> "AgentResponse":
        """Build a response object with secret config keys redacted."""
        return cls(
            id=agent_model.id,
            name=agent_model.name,
            description=agent_model.description,
            adapter_type=agent_model.adapter_type,
            endpoint_url=agent_model.endpoint_url,
            framework=agent_model.framework,
            config=_redact_config(agent_model.config),
        )


class AgentUpdate(BaseModel):
    """Fields that may be updated on an existing agent.

    Raw credentials (api_key, password, secret, token, ...) are redacted from
    responses and are never stored in plaintext beyond the config JSON column.
    Providers read long-lived credentials from environment variables instead.
    """
    name: Optional[str] = None
    description: Optional[str] = None
    adapter_type: Optional[str] = None
    endpoint_url: Optional[str] = None
    framework: Optional[str] = None
    config: Optional[Dict[str, Any]] = None
    vulnerability_profile: Optional[Dict[str, bool]] = None


class ConnectionTestResponse(BaseModel):
    agent_id: str
    adapter_type: str
    connected: bool
    healthy: bool
    latency_ms: Optional[float] = None
    error: Optional[str] = None
    details: Optional[Dict[str, Any]] = None
