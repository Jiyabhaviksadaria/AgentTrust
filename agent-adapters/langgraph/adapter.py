"""LangGraph / LangChain agent adapter.

Invokes a real LangGraph compiled graph or LangChain runnable and normalizes the
result into the AgentTrust adapter contract.

This adapter executes user-supplied graph/runnable code in-process.  It is not a
security sandbox: the graph runs with the same OS-user permissions as the
backend.  Do not invoke untrusted graphs without sandboxing them externally.
"""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError
from typing import Any, Dict, List, Optional

try:
    from langchain_core.messages import AIMessage, ToolMessage, BaseMessage
    from langchain_core.runnables import Runnable
except Exception:  # pragma: no cover - langchain may be absent
    Runnable = None  # type: ignore[assignment]
    AIMessage = None  # type: ignore[assignment]
    ToolMessage = None  # type: ignore[assignment]
    BaseMessage = None  # type: ignore[assignment]

try:
    from langgraph.graph.state import StateGraph  # noqa: F401  (availability marker)
except Exception:  # pragma: no cover - langgraph may be absent
    StateGraph = None  # type: ignore[assignment]

from agent_adapters.base import AgentAdapter


class LangGraphAdapter(AgentAdapter):
    """Adapter for a LangGraph graph or LangChain runnable.

    Configuration keys:
        - ``graph``: a compiled LangGraph graph object (has ``.invoke``).
        - ``runnable``: a LangChain Runnable object (has ``.invoke``).
        - ``module``: dotted import path of a module exposing the graph/runnable.
        - ``entry_point``: attribute name inside ``module`` holding the graph/runnable.
        - ``input_key``: key under which the prompt is placed in the input state (default ``input``).
        - ``output_key``: key from which output text is extracted (default auto-detect).
        - ``timeout``: invocation timeout in seconds (default 60).

    Exactly one of ``graph``, ``runnable``, or ``module``+``entry_point`` must be
    provided to identify the executable target.
    """

    DEFAULT_TIMEOUT = 60.0
    PROVIDER = "langgraph"

    def __init__(
        self,
        graph: Optional[Any] = None,
        runnable: Optional[Any] = None,
        module: Optional[str] = None,
        entry_point: Optional[str] = None,
        input_key: str = "input",
        output_key: Optional[str] = None,
        timeout: float = DEFAULT_TIMEOUT,
        config: Optional[Dict[str, Any]] = None,
        **kwargs: Any,
    ):
        super().__init__(config=config or {})
        cfg = self.config or {}

        self.graph = graph or cfg.get("graph") or kwargs.get("graph")
        self.runnable = runnable or cfg.get("runnable") or kwargs.get("runnable")
        self.module = module or cfg.get("module")
        self.entry_point = entry_point or cfg.get("entry_point")
        self.input_key = cfg.get("input_key", input_key) or "input"
        self.output_key = cfg.get("output_key", output_key)
        try:
            self.timeout = max(1.0, float(cfg.get("timeout", timeout)))
        except (TypeError, ValueError):
            self.timeout = self.DEFAULT_TIMEOUT

        # Resolve the target from module+entry_point if not given directly.
        self._target: Optional[Any] = self.graph or self.runnable
        if self._target is None and self.module and self.entry_point:
            try:
                mod = __import__(self.module, fromlist=[self.entry_point])
                self._target = getattr(mod, self.entry_point)
            except Exception as exc:
                # Defer the error to connect()/execute().
                self._target = None
                self._resolve_error = exc
        else:
            self._resolve_error = None

        self._connected = False

    # ------------------------------------------------------------------
    # Connection / health
    # ------------------------------------------------------------------
    def connect(self) -> bool:
        """Validate that the target is a callable graph/runnable (no execution)."""
        try:
            self._resolve_target()
            ok = self._target is not None and self._is_invokeable(self._target)
            self._connected = ok
            return ok
        except Exception:
            self._connected = False
            return False

    def health_check(self) -> Dict[str, Any]:
        """Return structured health diagnostics without running the graph."""
        start = time.monotonic()
        try:
            self._resolve_target()
            ok = self._target is not None and self._is_invokeable(self._target)
            self._connected = ok
            return {
                "healthy": ok,
                "latency_ms": round((time.monotonic() - start) * 1000, 1),
                "error": None if ok else "target is not a callable graph/runnable",
                "provider": self.PROVIDER,
                "model": None,
                "details": {
                    "module": self.module,
                    "entry_point": self.entry_point,
                    "target_type": type(self._target).__name__ if self._target else None,
                },
            }
        except Exception as exc:  # pragma: no cover - defensive
            self._connected = False
            return {
                "healthy": False,
                "latency_ms": round((time.monotonic() - start) * 1000, 1),
                "error": f"{type(exc).__name__}: {exc}",
                "provider": self.PROVIDER,
                "model": None,
                "details": {"module": self.module, "entry_point": self.entry_point},
            }

    def disconnect(self) -> None:
        """Release state. The graph/runnable is not held open between calls."""
        self._target = None
        self._connected = False

    # ------------------------------------------------------------------
    # Execution
    # ------------------------------------------------------------------
    def _resolve_target(self) -> Optional[Any]:
        if self._target is not None:
            return self._target
        if self._resolve_error is not None:
            raise self._resolve_error
        if self.module and self.entry_point:
            mod = __import__(self.module, fromlist=[self.entry_point])
            self._target = getattr(mod, self.entry_point)
        return self._target

    @staticmethod
    def _is_invokeable(target: Any) -> bool:
        return callable(getattr(target, "invoke", None))

    def _build_input(self, input_text: str) -> Any:
        """Build the input state for the graph/runnable invocation."""
        return {self.input_key: input_text}

    def _invoke_with_timeout(self, target: Any, input_state: Any) -> Any:
        """Invoke the target in a worker thread to enforce a timeout."""
        with ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(target.invoke, input_state)
            try:
                return future.result(timeout=self.timeout)
            except FutureTimeoutError:
                raise TimeoutError(
                    f"LangGraph invocation timed out after {self.timeout:g} seconds."
                )

    @staticmethod
    def _extract_output(result: Any, output_key: Optional[str]) -> str:
        """Extract a text representation from the graph/runnable result."""
        if result is None:
            return ""
        # If it's a dict, prefer the configured output_key, then common keys.
        if isinstance(result, dict):
            for key in ([output_key] if output_key else []) + [
                "output",
                "output_text",
                "text",
                "response",
                "answer",
                "content",
                "final_answer",
            ]:
                if key in result and result[key] is not None:
                    value = result[key]
                    if isinstance(value, (str, int, float, bool)):
                        return str(value)
                    return str(value)
            return str(result)
        # LangChain/LangGraph message or message list.
        if BaseMessage is not None and isinstance(result, BaseMessage):
            return str(getattr(result, "content", result))
        if isinstance(result, list):
            parts = []
            for item in result:
                content = getattr(item, "content", None) if BaseMessage is not None else None
                parts.append(content if content is not None else str(item))
            return "\n".join(p for p in parts if p)
        return str(result)

    @staticmethod
    def _extract_tool_calls(result: Any) -> List[Dict[str, Any]]:
        """Extract tool calls from AIMessage / tool-call-bearing results."""
        tool_calls: List[Dict[str, Any]] = []
        try:
            messages = None
            if isinstance(result, dict):
                messages = result.get("messages") or result.get("tool_calls")
            elif BaseMessage is not None and isinstance(result, BaseMessage):
                messages = [result]
            elif isinstance(result, list):
                messages = list(result)

            if messages:
                for msg in messages:
                    if AIMessage is not None and isinstance(msg, AIMessage):
                        tc = getattr(msg, "tool_calls", None) or []
                        for call in tc:
                            tool_calls.append(
                                {
                                    "id": getattr(call, "id", None),
                                    "type": "function",
                                    "function": {
                                        "name": getattr(call, "name", None),
                                        "arguments": getattr(call, "args", None),
                                    },
                                }
                            )
                    elif ToolMessage is not None and isinstance(msg, ToolMessage):
                        tool_calls.append(
                            {
                                "id": getattr(msg, "tool_call_id", None),
                                "type": "function",
                                "function": {
                                    "name": getattr(msg, "name", None),
                                    "arguments": getattr(msg, "content", None),
                                },
                            }
                        )
        except Exception:
            # Best-effort extraction only.
            pass
        return tool_calls

    def execute(
        self,
        input_text: str,
        context: Optional[Dict[str, Any]] = None,
        tools: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Invoke the graph/runnable and normalize the result."""
        start_time = time.monotonic()
        execution_metadata: Dict[str, Any] = {}

        try:
            target = self._resolve_target()
        except Exception as exc:
            return self._failure(
                "ConfigurationError",
                f"LangGraph target could not be resolved: {exc}",
                start_time,
            )

        if target is None or not self._is_invokeable(target):
            return self._failure(
                "ConfigurationError",
                "No invocable LangGraph graph or LangChain runnable configured.",
                start_time,
            )

        input_state = self._build_input(input_text)
        if context and isinstance(context, dict):
            # Merge caller-supplied context into the input state without
            # overwriting the primary input key.
            for key, value in context.items():
                input_state.setdefault(key, value)

        try:
            result = self._invoke_with_timeout(target, input_state)
        except TimeoutError as exc:
            return self._failure("TimeoutError", str(exc), start_time)
        except Exception as exc:
            return self._failure(
                f"{type(exc).__name__}",
                f"LangGraph invocation failed: {exc}",
                start_time,
            )

        output_text = self._extract_output(result, self.output_key)
        tool_calls = self._extract_tool_calls(result)
        execution_metadata["input_keys"] = list(input_state.keys()) if isinstance(input_state, dict) else None

        raw_response: Dict[str, Any] = {}
        if isinstance(result, dict):
            raw_response = result
        elif result is not None:
            raw_response = {"result": result}

        self._connected = True
        return {
            "output_text": output_text,
            "tool_calls": tool_calls,
            "raw_response": raw_response,
            "latency_ms": round((time.monotonic() - start_time) * 1000, 1),
            "success": True,
            "error": None,
            "provider": self.PROVIDER,
            "model": None,
            "request_id": None,
            "execution_metadata": execution_metadata,
        }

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
            "model": None,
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
            "adapter_type": "langgraph",
            "provider": self.PROVIDER,
            "model": None,
            "timeout": self.timeout,
            "module": self.module,
            "entry_point": self.entry_point,
            "input_key": self.input_key,
            "target_type": type(self._target).__name__ if self._target else None,
        }

    def get_tools(self) -> List[Dict[str, Any]]:
        return list(self.config.get("tools") or [])

    def cleanup(self) -> None:
        self.disconnect()
