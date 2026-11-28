"""Gemini agent adapter using the official Google Gen AI Python SDK.

Sends real requests to the Gemini API and normalizes the provider response into
the AgentTrust adapter contract.

Credentials are read exclusively from environment variables (``GEMINI_API_KEY``)
and are never stored in the database, logged, or returned in metadata/responses.
"""

from __future__ import annotations

import os
import time
from typing import Any, Dict, List, Optional

try:
    from google import genai
    from google.genai import types as genai_types
except Exception:  # pragma: no cover - SDK may be absent in some environments
    genai = None  # type: ignore[assignment]
    genai_types = None  # type: ignore[assignment]

from agent_adapters.base import AgentAdapter


class GeminiAdapter(AgentAdapter):
    """Adapter for Google Gemini models.

    Configuration keys (all optional; credentials come from the environment):
        - ``model``: model identifier (default: ``GEMINI_MODEL`` env or ``gemini-1.5-flash``)
        - ``timeout``: request timeout in seconds (default 60)
        - ``max_output_tokens``: maximum output tokens
        - ``temperature``: sampling temperature
        - ``top_p``: nucleus sampling
        - ``top_k``: top-k sampling
        - ``tools``: list of function-declaration dicts
        - ``system_instruction``: system instruction text

    Environment variables:
        - ``GEMINI_API_KEY`` (required): Gemini API key.
        - ``GEMINI_MODEL`` (optional): default model.
    """

    DEFAULT_MODEL = "gemini-1.5-flash"
    DEFAULT_TIMEOUT = 60.0
    PROVIDER = "gemini"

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

        if genai is None:
            self._sdk_available = False
        else:
            self._sdk_available = True

        # API key: explicit argument beats env; never store it on the instance.
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY")
        if not self.api_key:
            self.api_key = None

        # Model: explicit argument > config > env > sensible default.
        self.model = (
            model
            or cfg.get("model")
            or os.environ.get("GEMINI_MODEL")
            or self.DEFAULT_MODEL
        )

        try:
            self.timeout = max(1.0, float(cfg.get("timeout", timeout)))
        except (TypeError, ValueError):
            self.timeout = self.DEFAULT_TIMEOUT

        self.max_output_tokens = cfg.get("max_output_tokens")
        self.temperature = cfg.get("temperature")
        self.top_p = cfg.get("top_p")
        self.top_k = cfg.get("top_k")
        self.system_instruction = cfg.get("system_instruction")
        self.tools = list(cfg.get("tools") or kwargs.get("tools") or [])

        self._client: Optional[Any] = None

    # ------------------------------------------------------------------
    # Connection / health
    # ------------------------------------------------------------------
    def _build_client(self) -> Any:
        if self._client is None:
            if not self._sdk_available:
                raise RuntimeError("google-genai SDK is not installed.")
            if not self.api_key:
                raise RuntimeError("GEMINI_API_KEY is not configured.")
            # genai.Client does not make a network call at construction time.
            self._client = genai.Client(api_key=self.api_key)
        return self._client

    def connect(self) -> bool:
        """Validate that the API key and SDK are present and a client can be built."""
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
                "details": {"sdk_available": self._sdk_available, "configured": bool(self.api_key)},
            }
        except Exception as exc:  # pragma: no cover - defensive
            return {
                "healthy": False,
                "latency_ms": round((time.monotonic() - start) * 1000, 1),
                "error": f"{type(exc).__name__}: {exc}",
                "provider": self.PROVIDER,
                "model": self.model,
                "details": {"sdk_available": self._sdk_available, "configured": bool(self.api_key)},
            }

    def disconnect(self) -> None:
        """Release the SDK client handle. No credentials are retained."""
        self._client = None
        self._connected = False

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _build_generate_config(self) -> Optional[Any]:
        """Build a GenerateContentConfig if any generation options are set."""
        if genai_types is None:
            return None
        kwargs: Dict[str, Any] = {}
        if self.max_output_tokens is not None:
            kwargs["max_output_tokens"] = self.max_output_tokens
        if self.temperature is not None:
            kwargs["temperature"] = self.temperature
        if self.top_p is not None:
            kwargs["top_p"] = self.top_p
        if self.top_k is not None:
            kwargs["top_k"] = self.top_k
        if self.system_instruction:
            kwargs["system_instruction"] = self.system_instruction
        if self.tools:
            kwargs["tools"] = self.tools
        if not kwargs:
            return None
        return genai_types.GenerateContentConfig(**kwargs)

    @staticmethod
    def _extract_tool_calls(candidates: Any) -> List[Dict[str, Any]]:
        """Extract function calls from Gemini candidate content parts."""
        tool_calls: List[Dict[str, Any]] = []
        try:
            for candidate in candidates or []:
                content = getattr(candidate, "content", None)
                if content is None:
                    continue
                parts = getattr(content, "parts", None) or []
                for part in parts:
                    fc = getattr(part, "function_call", None)
                    if fc is None:
                        continue
                    tool_calls.append(
                        {
                            "id": getattr(fc, "id", None),
                            "type": "function",
                            "function": {
                                "name": getattr(fc, "name", None),
                                "arguments": getattr(fc, "args", None),
                            },
                        }
                    )
        except Exception:
            # Best-effort extraction; never fail the whole response over tool parsing.
            pass
        return tool_calls

    # ------------------------------------------------------------------
    # Execution
    # ------------------------------------------------------------------
    def execute(
        self,
        input_text: str,
        context: Optional[Dict[str, Any]] = None,
        tools: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Send a content-generation request to Gemini and normalize the response."""
        start_time = time.monotonic()
        request_id: Optional[str] = None
        model_used: Optional[str] = None

        try:
            client = self._build_client()
        except Exception as exc:
            return self._failure(
                "ConfigurationError",
                f"Gemini client could not be constructed: {exc}",
                start_time,
            )

        # Build the contents list.  ``context`` may carry prior ``contents``.
        contents: List[Any] = []
        if context and isinstance(context.get("contents"), list):
            contents.extend(context["contents"])
        contents.append(input_text)

        call_tools = tools if tools is not None else self.tools
        config = self._build_generate_config()
        if call_tools and config is not None and genai_types is not None:
            # Merge per-call tools into the existing config if possible.
            try:
                existing_tools = list(getattr(config, "tools", None) or [])
                existing_tools.extend(call_tools)
                config.tools = existing_tools
            except Exception:
                pass

        try:
            response = client.models.generate_content(
                model=self.model,
                contents=contents,
                config=config,
            )
        except Exception as exc:
            msg = str(exc)
            lower = msg.lower()
            if any(term in lower for term in ("api key", "authentication", "unauthorized", "401", "403")):
                error_type = "AuthenticationError"
                message = "Gemini authentication failed (check GEMINI_API_KEY)."
            elif any(term in lower for term in ("quota", "rate limit", "429")):
                error_type = "RateLimitError"
                message = "Gemini rate limit or quota exceeded."
            elif any(term in lower for term in ("timeout", "deadline", "504")):
                error_type = "APITimeoutError"
                message = "Gemini request timed out."
            else:
                error_type = f"{type(exc).__name__}"
                message = f"Gemini request failed: {exc}"
            return self._failure(
                error_type,
                message,
                start_time,
                provider=self.PROVIDER,
                model=self.model,
            )

        # Normalize the provider response.
        try:
            model_used = getattr(response, "model", None) or self.model
            request_id = getattr(response, "response_id", None) or getattr(response, "id", None)

            output_text = getattr(response, "text", None) or ""
            tool_calls: List[Dict[str, Any]] = []
            candidates = getattr(response, "candidates", None)
            if candidates:
                tool_calls = self._extract_tool_calls(candidates)

            usage_metadata = getattr(response, "usage_metadata", None)
            execution_metadata: Dict[str, Any] = {}
            if usage_metadata is not None:
                execution_metadata["usage"] = {
                    "prompt_token_count": getattr(usage_metadata, "prompt_token_count", None),
                    "candidates_token_count": getattr(usage_metadata, "candidates_token_count", None),
                    "total_token_count": getattr(usage_metadata, "total_token_count", None),
                }

            # Best-effort raw response serialization.
            raw_response: Dict[str, Any] = {}
            try:
                raw_response = {"text": output_text}
            except Exception:
                raw_response = {}

            self._connected = True
            return {
                "output_text": output_text,
                "tool_calls": tool_calls,
                "raw_response": raw_response,
                "latency_ms": round((time.monotonic() - start_time) * 1000, 1),
                "success": True,
                "error": None,
                "provider": self.PROVIDER,
                "model": model_used,
                "request_id": request_id,
                "execution_metadata": execution_metadata,
            }
        except Exception as exc:
            return self._failure(
                "ResponseNormalizationError",
                f"Gemini response could not be normalized: {exc}",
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
            "adapter_type": "gemini",
            "provider": self.PROVIDER,
            "model": self.model,
            "timeout": self.timeout,
            "sdk_available": self._sdk_available,
            "configured": bool(self.api_key),
            "tools": self.tools,
        }

    def get_tools(self) -> List[Dict[str, Any]]:
        return list(self.tools)

    def cleanup(self) -> None:
        self.disconnect()
