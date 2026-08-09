from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional


class AgentAdapter(ABC):
    """
    Standard interface for all Agent Adapters in AgentTrust.
    Adapters connect the Evaluation Engine to target AI Agents regardless of where or how they run.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}

    @abstractmethod
    def connect(self) -> bool:
        """Establishes connection to the target agent."""
        pass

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
            "error": Optional[str]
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
