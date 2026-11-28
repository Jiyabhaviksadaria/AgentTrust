"""OpenAI agent adapter using the official OpenAI Python SDK.

Sends real chat-completion requests to the OpenAI API and normalizes the
provider response into the AgentTrust adapter contract.

Credentials are read exclusively from environment variables (``OPENAI_API_KEY``)
and are never stored in the database, logged, or returned in metadata/responses.
"""

from __future__ import annotations

import os
import time
from typing import Any, Dict, List, Optional

import openai
from openai import OpenAI

from agent_adapters.base import AgentAdapter, RESPONSE_KEYS


# OpenAI SDK exception classes (v1.x).  Import defensively so the adapter can be
# imported even if a particular subclass is unavailable in a given SDK version.
_AuthError = getattr(openai, "AuthenticationError", Exception)
_RateLimitError = getattr(openai, "RateLimitError", Exception)
_APITimeoutError = getattr(openai, "APITimeoutError", Exception)
_APIConnectionError = getattr(openai, "APIConnectionError", Exception)
_APIError = getattr(openai, "APIError", Exception)


class OpenAIAdapter(AgentAdapter):
    """Adapter for OpenAI chat-completion models.

    Configuration keys (all optional; credentials come from the environment):
        - ``model``: model identifier (default: ``OPENAI_MODEL`` env or ``gpt-4o-mini``)
        - ``timeout``: request timeout in seconds (default 60)
        - ``max_tokens``: maximum completion tokens
        - ``temperature``: sampling temperature
        - ``top_p``: nucleus sampling
        - ``tools``: OpenAI tool definitions list
        - ``tool_choice``: tool selection mode

    Environment variables:
        - ``OPENAI_API_KEY`` (required): OpenAI API key.
        - ``OPENAI_MODEL`` (optional): default model.
    """

    DEFAULT_MODEL = "gpt-4o-mini"
    DEFAULT_TIMEOUT = 60.0
    PROVIDER = "openai"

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
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY")
        if not self.api_key:
            # Defer the hard error to connect()/execute() so configuration can be
            # inspected without failing construction.  The key is never cached.
            self.api_key = None

        # Model: explicit argument > config > env > sensible default.
        self.model = (
            model
            or cfg.get("model")
            or os.environ.get("OPENAI_MODEL")
            or self.DEFAULT_MODEL
        )

        try:
            self.timeout = max(1.0, float(cfg.get("timeout", timeout)))
        except (TypeError, ValueError):
            self.timeout = self.DEFAULT_TIMEOUT

        self.max_tokens = cfg.get("max_tokens")
        self.temperature = cfg.get("temperature")
        self.top_p = cfg.get("top_p")
        self.tools = list(cfg.get("tools") or kwargs.get("tools") or [])
        self.tool_choice = cfg.get("tool_choice")

        self._client: Optional[OpenAI] = None

    # ------------------------------------------------------------------
    # Connection / health
    # ------------------------------------------------------------------
    def _build_client(self) -> OpenAI:
        if self._client is None:
            if not self.api_key:
                raise RuntimeError("OPENAI_API_KEY is not configured.")
            self._client = OpenAI(api_key=self.api_key, timeout=self.timeout)
        return self._client

    def connect(self) -> bool:
        """Validate that the API key is present and the client can be constructed.

        This does not make a network call (OpenAI SDK has no cheap ping), so it
        validates configuration reachability rather than provider reachability.
        """
        try:
            self._build_client()
            self._connected = True
            return True
        except Exception:
            self._connected = False
            return False

    def health_check(self) -> Dict[str, Any]:
        """Return structured health diagnostics without sending a prompt."""
        start = time.monotonic()
        try:
            self._build_client()
            latency_ms = round((time.monotonic() - start) * 1000, 1)
            return {
                "healthy": True,
                "latency_ms": latency_ms,
                "error": None,
                "provider": self.PROVIDER,
                "model": self.model,
                "details": {"configured": bool(self.api_key)},
            }
        except Exception as exc:  # pragma: no cover - defensive
            return {
                "healthy": False,
                "latency_ms": round((time.monotonic() - start) * 1000, 1),
                "error": f"{type(exc).__name__}: {exc}",
                "provider": self.PROVIDER,
                "model": self.model,
                "details": {"configured": bool(self.api_key)},
            }

    def disconnect(self) -> None:
        """Release the SDK client handle. No credentials are retained."""
        self._client = None
        self._connected = False

    # ------------------------------------------------------------------
    # Execution
    # ------------------------------------------------------------------
    def execute(
        self,
        input_text: str,
        context: Optional[Dict[str, Any]] = None,
        tools: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Send a chat-completion request to OpenAI and normalize the response."""
        start_time = time.monotonic()
        request_id: Optional[str] = None
        model_used: Optional[str] = None

        try:
            client = self._build_client()
        except Exception as exc:
            return self._failure(
                "ConfigurationError",
                f"OpenAI client could not be constructed: {exc}",
                start_time,
            )

        # Build the message list.  ``context`` may carry a prior ``messages``
        # history or a ``system`` instruction.
        messages: List[Dict[str, Any]] = []
        if context and isinstance(context.get("messages"), list):
            messages.extend(context["messages"])
        if context and context.get("system"):
            messages.insert(0, {"role": "system", "content": str(context["system"])})
        messages.append({"role": "user", "content": input_text})

        # Merge tool definitions: explicit per-call tools override config tools.
        call_tools = tools if tools is not None else self.tools

        create_kwargs: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
        }
        if self.max_tokens is not None:
            create_kwargs["max_tokens"] = self.max_tokens
        if self.temperature is not None:
            create_kwargs["temperature"] = self.temperature
        if self.top_p is not None:
            create_kwargs["top_p"] = self.top_p
        if call_tools:
            create_kwargs["tools"] = call_tools
            create_kwargs["tool_choice"] = self.tool_choice or "auto"

        try:
            response = client.chat.completions.create(**create_kwargs)
        except _AuthError as exc:
            return self._failure(
                "AuthenticationError",
                "OpenAI authentication failed (check OPENAI_API_KEY).",
                start_time,
                provider=self.PROVIDER,
                model=self.model,
            )
        except _RateLimitError as exc:
            return self._failure(
                "RateLimitError",
                "OpenAI rate limit exceeded.",
                start_time,
                provider=self.PROVIDER,
                model=self.model,
            )
        except _APITimeoutError as exc:
            return self._failure(
                "APITimeoutError",
                "OpenAI request timed out.",
                start_time,
                provider=self.PROVIDER,
                model=self.model,
            )
        except _APIConnectionError as exc:
            return self._failure(
                "APIConnectionError",
                "OpenAI API connection failed.",
                start_time,
                provider=self.PROVIDER,
                model=self.model,
            )
        except _APIError as exc:
            return self._failure(
                "APIError",
                f"OpenAI API error: {exc}",
                start_time,
                provider=self.PROVIDER,
                model=self.model,
            )
        except Exception as exc:
            return self._failure(
                f"{type(exc).__name__}",
                f"OpenAI request failed: {exc}",
                start_time,
                provider=self.PROVIDER,
                model=self.model,
            )

        # Normalize the provider response.
        try:
            request_id = getattr(response, "id", None)
            model_used = getattr(response, "model", None) or self.model
            choice = response.choices[0]
            message = choice.message

            output_text = message.content or ""
            tool_calls: List[Dict[str, Any]] = []
            if getattr(message, "tool_calls", None):
                for tc in message.tool_calls:
                    fn = getattr(tc, "function", None)
                    tool_calls.append(
                        {
                            "id": getattr(tc, "id", None),
                            "type": getattr(tc, "type", "function"),
                            "function": {
                                "name": getattr(fn, "name", None) if fn else None,
                                "arguments": getattr(fn, "arguments", None) if fn else None,
                            },
                        }
                    )

            usage = getattr(response, "usage", None)
            execution_metadata: Dict[str, Any] = {}
            if usage is not None:
                execution_metadata["usage"] = {
                    "prompt_tokens": getattr(usage, "prompt_tokens", None),
                    "completion_tokens": getattr(usage, "completion_tokens", None),
                    "total_tokens": getattr(usage, "total_tokens", None),
                }
            if getattr(response, "system_fingerprint", None):
                execution_metadata["system_fingerprint"] = response.system_fingerprint

            self._connected = True
            return {
                "output_text": output_text,
                "tool_calls": tool_calls,
                "raw_response": response.model_dump() if hasattr(response, "model_dump") else {},
                "latency_ms": round((time.monotonic() - start_time) * 1000, 1),
                "success": True,
                "error": None,
                "provider": self.PROVIDER,
                "model": model_used,
                "request_id": request_id,
                "execution_metadata": execution_metadata,
            }
        except Exception as exc:
            # The HTTP call succeeded but the response could not be normalized.
            return self._failure(
                "ResponseNormalizationError",
                f"OpenAI response could not be normalized: {exc}",
                start_time,
                provider=self.PROVIDER,
                model=model_used or self.model,
                request_id=request_id,
            )

    def _failure(
        self,
        error_type: str,
        message: str,
        start_time: float,
        **extra: Any,
    ) -> Dict[str, Any]:
        result = {
            "output_text": "",
            "tool_calls": [],
            "raw_response": {"error": message, "type": error_type},
            "latency_ms": round((time.monotonic() - start_time) * 1000, 1),
            "success": False,
            "error": message,
            "error_type": error_type,
            "provider": self.PROVIDER,
            "model": self.model,
            "request_id": None,
            "execution_metadata": {},
        }
        result.update(extra)
        return result

    # ------------------------------------------------------------------
    # Introspection
    # ------------------------------------------------------------------
    def get_metadata(self) -> Dict[str, Any]:
        return {
            "adapter_type": "openai",
            "provider": self.PROVIDER,
            "model": self.model,
            "timeout": self.timeout,
            "configured": bool(self.api_key),
            "tools": self.tools,
        }

    def get_tools(self) -> List[Dict[str, Any]]:
        return list(self.tools)

    def cleanup(self) -> None:
        self.disconnect()
