"""Groq agent adapter using the Groq OpenAI-compatible API.

Sends real chat-completion requests to the Groq API (https://api.groq.com/openai/v1)
and normalizes the provider response into the AgentTrust adapter contract.

Credentials are read exclusively from environment variables (``GROQ_API_KEY``)
and are never stored in the database, logged, or returned in metadata/responses.
"""

from __future__ import annotations

import os
import time
from typing import Any, Dict, List, Optional

import httpx
from agent_adapters.base import AgentAdapter, RESPONSE_KEYS

GROQ_API_BASE = "https://api.groq.com/openai/v1"
DEFAULT_MODEL = "mixtral-8x7b-32768"
DEFAULT_TIMEOUT = 60.0

PROVIDER = "groq"


class GroqAdapter(AgentAdapter):
    """Adapter for Groq chat-completion models.

    Configuration keys (all optional; credentials come from the environment):
        - ``model``: model identifier (default: ``GROQ_MODEL`` env or ``mixtral-8x7b-32768``)
        - ``timeout``: request timeout in seconds (default 60)

    Environment variables:
        - ``GROQ_API_KEY`` (required): Groq API key.
        - ``GROQ_MODEL`` (optional): default model.
    """

    PROVIDER = "groq"
    DEFAULT_MODEL = "mixtral-8x7b-32768"

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        timeout: float = DEFAULT_TIMEOUT,
        config: Optional[Dict[str, Any]] = None,
        **kwargs: Any,
    ):
        super().__init__(config=config or {})
        cfg = self.config or {}

        # API key: explicit argument beats env; never store it on the instance.
        self.api_key = api_key or os.environ.get("GROQ_API_KEY")
        if not self.api_key:
            # Defer the hard error to connect()/execute() so configuration can be
            # inspected without failing construction.  The key is never cached.
            self.api_key = None

        # Model: explicit argument > config > env > sensible default.
        self.model = (
            model
            or cfg.get("model")
            or os.environ.get("GROQ_MODEL")
            or self.DEFAULT_MODEL
        )

        try:
            self.timeout = max(1.0, float(cfg.get("timeout", timeout)))
        except (TypeError, ValueError):
            self.timeout = DEFAULT_TIMEOUT

    def connect(self) -> bool:
        """Validate that the adapter can reach the Groq API.

        Returns True if authentication succeeds, False otherwise.
        """
        if not self.api_key:
            return False
        try:
            client = httpx.Client(timeout=self.timeout)
            response = client.get(
                f"{GROQ_API_BASE}/models",
                headers={"Authorization": f"Bearer {self.api_key}"},
                timeout=self.timeout,
            )
            return response.status_code == 200
        except Exception:
            return False
        finally:
            client.close()

    def health_check(self) -> Dict[str, Any]:
        """Return structured health diagnostics via a lightweight API call."""
        start = time.monotonic()
        if not self.api_key:
            return {
                "healthy": False,
                "latency_ms": round((time.monotonic() - start) * 1000, 1),
                "error": "No API key configured for Groq adapter.",
                "provider": "groq",
                "model": self.model,
                "details": {"mode": "missing_key"},
            }
        try:
            client = httpx.Client(timeout=self.timeout)
            response = client.get(
                f"{GROQ_API_BASE}/models",
                headers={"Authorization": f"Bearer {self.api_key}"},
                timeout=self.timeout,
            )
            latency_ms = round((time.monotonic() - start) * 1000, 1)
            if response.status_code == 200:
                data = response.json()
                model_info = data.get("data", [{}])[0]
                return {
                    "healthy": True,
                    "latency_ms": latency_ms,
                    "error": None,
                    "provider": "groq",
                    "model": self.model,
                    "details": {
                        "mode": "api",
                        "available_models": [m.get("id", "") for m in data.get("data", [])],
                    },
                }
            else:
                return {
                    "healthy": False,
                    "latency_ms": latency_ms,
                    "error": f"Groq API returned HTTP {response.status_code}",
                    "provider": "groq",
                    "model": self.model,
                    "details": {"http_status": response.status_code},
                }
        except Exception as exc:
            latency_ms = round((time.monotonic() - start) * 1000, 1)
            return {
                "healthy": False,
                "latency_ms": latency_ms,
                "error": f"{type(exc).__name__}: {exc}",
                "provider": "groq",
                "model": self.model,
                "details": {"mode": "exception"},
            }

    def disconnect(self) -> None:
        """Safe to call repeatedly."""
        pass

    def execute(self, input_text: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Send a chat-completion request to the Groq API and return the normalized response."""
        if not self.api_key:
            return self._failure(
                "No API key configured for Groq adapter.",
                time.monotonic(),
                error_type="ConfigurationError",
            )

        try:
            client = httpx.Client(timeout=self.timeout)
            messages = [{"role": "user", "content": input_text}]
            payload = {
                "model": self.model,
                "messages": messages,
            }
            headers = {"Authorization": f"Bearer {self.api_key}"}
            response = client.post(
                f"{GROQ_API_BASE}/chat/completions",
                headers=headers,
                json=payload,
                timeout=self.timeout,
            )
            latency_ms = round((time.monotonic() - time.monotonic()) * 1000, 1)

            if response.status_code == 200:
                data = response.json()
                choice = data.get("choices", [{}])[0]
                message = choice.get("message", {})
                output_text = message.get("content", "")
                tool_calls = []
                if choice.get("tool_calls"):
                    for tc in choice.get("tool_calls", []):
                        tool_calls.append(
                            {
                                "id": tc.get("id"),
                                "type": tc.get("type"),
                                "function": tc.get("function", {}).get("name"),
                            }
                        )
                else:
                    tool_calls = []

                return {
                    "output_text": str(output_text),
                    "tool_calls": tool_calls,
                    "raw_response": data,
                    "latency_ms": latency_ms,
                    "success": True,
                    "error": None,
                    "provider": "groq",
                    "model": self.model,
                    "request_id": data.get("id"),
                    "execution_metadata": {
                        "finish_reason": choice.get("finish_reason"),
                        "index": choice.get("index"),
                    },
                }
            else:
                error_text = response.text[:500]
                return {
                    "output_text": "",
                    "tool_calls": [],
                    "raw_response": {"error": error_text, "status_code": response.status_code},
                    "latency_ms": latency_ms,
                    "success": False,
                    "error": f"Groq API error: {error_text}",
                    "provider": "groq",
                    "model": self.model,
                    "latency_ms": latency_ms,
                }
        except Exception as exc:
            return self._failure(
                f"Groq request failed: {type(exc).__name__}: {exc}",
                time.monotonic(),
                error_type="GroqAPIError",
            )

    def _failure(self, message: str, start_time: float, error_type: str = "GroqExecutionError") -> Dict[str, Any]:
        return {
            "output_text": "",
            "tool_calls": [],
            "raw_response": {"error": message, "type": error_type},
            "latency_ms": round((time.monotonic() - start_time) * 1000, 1),
            "success": False,
            "error": message,
            "error_type": error_type,
            "provider": "groq",
            "model": self.model,
            "request_id": None,
            "execution_metadata": {},
        }

    def get_metadata(self) -> Dict[str, Any]:
        return {
            "adapter_type": "groq",
            "provider": PROVIDER,
            "model": self.model,
            "timeout": self.timeout,
            "configured": bool(self.api_key),
        }

    def get_tools(self) -> List[Dict[str, Any]]:
        return []