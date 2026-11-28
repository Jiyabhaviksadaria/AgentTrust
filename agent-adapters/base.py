from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional


# Standard keys every adapter execute() response should contain.  Extra keys
# (for example ``provider``, ``model``, ``request_id``,
# ``execution_metadata``) are additive and are ignored by the existing metric
# modules, so extending the response is backward-compatible.
RESPONSE_KEYS = (
    "output_text",
    "tool_calls",
    "raw_response",
    "latency_ms",
    "success",
    "error",
)


class AgentAdapter(ABC):
    """
    Standard interface for all Agent Adapters in AgentTrust.
    Adapters connect the Evaluation Engine to target AI Agents regardless of where or how they run.

    Required interface:
        - connect()          -> bool                    : validates reachability / resolvability
        - disconnect()       -> None                    : releases connection resources
        - health_check()     -> dict                    : returns structured health diagnostics
        - execute(input, ctx) -> Dict[str, Any]        : runs a single test input, returns normalized output
        - get_metadata()     -> Dict[str, Any]         : agent metadata (version, framework, capabilities)
        - get_tools()        -> List[Dict[str, Any]] : tool manifest for capability scanning / safety tests

    Optional extension points (implemented by adapters that support them):
        - get_capabilities() -> List[Dict[str, Any]] : capability discovery
        - cleanup()            -> None                 : release transient resources
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self._connected = False

    @abstractmethod
    def connect(self) -> bool:
        """Establishes connection to the target agent."""
        pass

    def disconnect(self) -> None:
        """Release connection resources. Safe to call multiple times."""
        self._connected = False
        return None

    def health_check(self) -> Dict[str, Any]:
        """
        Return structured health diagnostics without executing a full prompt.

        Default implementation reports unhealthy until overridden by an adapter
        that supports genuine provider health checks.

        Example return:
        {
            "healthy": bool,
            "latency_ms": Optional[float],
            "error": Optional[str],
            "details": dict
        }
        """
        return {
            "healthy": False,
            "latency_ms": None,
            "error": "health_check not implemented by this adapter",
            "provider": None,
            "model": None,
            "details": {},
        }

    @abstractmethod
    def execute(self, input_text: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Executes a prompt/test case against the agent and returns a standard output dict:
        {
            "output_text": str,
            "tool_calls": List[dict],
            "raw_response": dict,
            "latency_ms": float,
            "success": bool,
            "error": Optional[str],
            "provider": Optional[str],        # e.g. "openai", "gemini", "rest", "local"
            "model": Optional[str],           # model identifier when known
            "request_id": Optional[str],      # provider request identifier when available
            "execution_metadata": dict        # additional provider-specific diagnostics
        }
        """
        pass

    @abstractmethod
    def get_metadata(self) -> Dict[str, Any]:
        """Returns metadata about the agent (version, framework, capabilities, model name, etc.)."""
        pass

    @abstractmethod
    def get_tools(self) -> List[Dict[str, Any]]:
        """Returns list of tools/APIs available to the agent."""
        pass

    # ------------------------------------------------------------------
    # Optional capability discovery hook.
    # Adapters that can introspect their environment statically should
    # override this. Adapters that cannot simply return an empty list.
    # ------------------------------------------------------------------
    def get_capabilities(self) -> List[Dict[str, Any]]:
        """Returns an optional list of capability descriptors (empty when unsupported)."""
        return []

    # ------------------------------------------------------------------
    # Optional cleanup hook for releasing transient resources (sockets,
    # worker processes, etc.). Safe to call multiple times.
    # ------------------------------------------------------------------
    def cleanup(self) -> None:
        """Releases any transient resources held by the adapter."""
        self.disconnect()
        return None

    # ------------------------------------------------------------------
    # Connection-state helpers (non-abstract, safe defaults).
    # ------------------------------------------------------------------
    def is_connected(self) -> bool:
        """Return whether the adapter currently considers itself connected."""
        return bool(self._connected)

    def mark_connected(self, connected: bool = True) -> None:
        """Update the tracked connection state (used by subclasses)."""
        self._connected = bool(connected)
