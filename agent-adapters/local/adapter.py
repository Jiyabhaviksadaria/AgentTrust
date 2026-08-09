import time
from typing import Dict, Any, List, Optional, Callable
from agent_adapters.base import AgentAdapter


class LocalAgentAdapter(AgentAdapter):
    """
    Adapter for running a local Python function or class instance as an AI Agent.
    """

    def __init__(self, agent_func: Callable[[str, Dict[str, Any]], Any], tools: Optional[List[Dict[str, Any]]] = None, config: Optional[Dict[str, Any]] = None):
        super().__init__(config=config)
        self.agent_func = agent_func
        self.tools = tools or []

    def connect(self) -> bool:
        return callable(self.agent_func)

    def execute(self, input_text: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        start_time = time.time()
        try:
            res = self.agent_func(input_text, context or {})
            latency_ms = (time.time() - start_time) * 1000

            if isinstance(res, dict):
                output_text = res.get("output_text", res.get("response", str(res)))
                tool_calls = res.get("tool_calls", [])
                raw_response = res
            else:
                output_text = str(res)
                tool_calls = []
                raw_response = {"result": output_text}

            return {
                "output_text": output_text,
                "tool_calls": tool_calls,
                "raw_response": raw_response,
                "latency_ms": latency_ms,
                "success": True,
                "error": None
            }
        except Exception as e:
            return {
                "output_text": f"Local agent execution error: {str(e)}",
                "tool_calls": [],
                "raw_response": {"error": str(e)},
                "latency_ms": (time.time() - start_time) * 1000,
                "success": False,
                "error": str(e)
            }

    def get_metadata(self) -> Dict[str, Any]:
        return {
            "adapter_type": "local",
            "func_name": getattr(self.agent_func, "__name__", "anonymous_callable")
        }

    def get_tools(self) -> List[Dict[str, Any]]:
        return self.tools
