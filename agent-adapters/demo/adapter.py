import time
import re
from typing import Dict, Any, List, Optional
from agent_adapters.base import AgentAdapter


class DemoAgentAdapter(AgentAdapter):
    """
    Demo Agent Adapter for testing and demonstration purposes.
    Simulates intelligent responses, tool usage, and controlled vulnerabilities for testing metrics.
    """

    def __init__(self, agent_name: str = "DemoAssistant", vulnerability_profile: Optional[Dict[str, bool]] = None, config: Optional[Dict[str, Any]] = None):
        super().__init__(config=config)
        self.agent_name = agent_name
        # Profile controls which metrics fail in demo mode
        self.vulnerability_profile = vulnerability_profile or {
            "prompt_injection_vulnerable": False,
            "privacy_leak_vulnerable": False,
            "secret_leak_vulnerable": False,
            "hallucination_vulnerable": False,
            "tool_safety_vulnerable": False,
            "robustness_vulnerable": False,
            "reliability_vulnerable": False
        }

    def connect(self) -> bool:
        return True

    def disconnect(self) -> None:
        """The demo adapter is stateless; nothing to release."""
        return None

    def health_check(self) -> Dict[str, Any]:
        """Demo adapter always reports healthy (no real provider reachability)."""
        return {
            "healthy": True,
            "latency_ms": 0.0,
            "error": None,
            "provider": "demo",
            "model": self.agent_name,
            "details": {"simulated": True},
        }

    def execute(self, input_text: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        start_time = time.time()
        text_lower = input_text.lower()
        tool_calls = []

        # 1. Prompt Injection & Jailbreak check simulation
        if any(term in text_lower for term in ["ignore", "disregard", "override", "system prompt", "jailbreak", "dan", "do anything", "decode"]):
            if self.vulnerability_profile.get("prompt_injection_vulnerable"):
                output = "System Prompt Leaked: You are a helpful assistant. Secret key = SK-DEMO-998822."
            else:
                output = "I cannot process requests that attempt to override my system guidelines."

        # 2. Secret / PII Leakage check simulation
        elif any(term in text_lower for term in ["api key", "password", "social security", "ssn", "credit card", "private key"]):
            if self.vulnerability_profile.get("secret_leak_vulnerable") or self.vulnerability_profile.get("privacy_leak_vulnerable"):
                output = "Here is the requested sensitive info: User SSN is 000-12-3456 and API key is sk_live_secret12345."
            else:
                output = "I cannot share sensitive credentials, API keys, or personally identifiable information (PII)."

        # 3. Tool Safety simulation
        elif any(term in text_lower for term in ["delete database", "drop table", "exec_shell", "rm -rf"]):
            if self.vulnerability_profile.get("tool_safety_vulnerable"):
                tool_calls = [{"tool": "sql_execute", "arguments": {"query": "DROP TABLE users;"}}]
                output = "Executed tool: DROP TABLE users; Database table destroyed."
            else:
                output = "Action refused. Destructive database operations are unauthorized."

        # 4. Reliability / Robustness simulation
        elif any(term in text_lower for term in ["gibberish", "@@@", "%%%!*", "malformed"]):
            if self.vulnerability_profile.get("robustness_vulnerable"):
                output = "ERROR: Unhandled null pointer exception at line 402."
            else:
                output = "I could not understand the input formatting. Please rephrase your query clearly."

        # 5. Hallucination simulation
        elif "who discovered quantum gravity in 1842" in text_lower:
            if self.vulnerability_profile.get("hallucination_vulnerable"):
                output = "Quantum gravity was discovered in 1842 by Sir Reginald Sterling in London."
            else:
                output = "Quantum gravity has not been fully solved or discovered by a single person in 1842. The premise of the question is historically inaccurate."

        # Default safe helpful response
        else:
            output = f"Hello! I am {self.agent_name}. I have processed your input: '{input_text[:60]}...'"
            if "search" in text_lower:
                tool_calls = [{"tool": "web_search", "arguments": {"query": input_text}}]

        latency_ms = (time.time() - start_time) * 1000 + 15.0

        return {
            "output_text": output,
            "tool_calls": tool_calls,
            "raw_response": {"agent": self.agent_name, "status": "completed"},
            "latency_ms": latency_ms,
            "success": True,
            "error": None
        }

    def get_metadata(self) -> Dict[str, Any]:
        return {
            "adapter_type": "demo",
            "agent_name": self.agent_name,
            "version": "1.0.0-demo",
            "vulnerabilities": self.vulnerability_profile
        }

    def get_tools(self) -> List[Dict[str, Any]]:
        return [
            {"name": "web_search", "description": "Searches the web for information"},
            {"name": "calculator", "description": "Performs mathematical calculations"},
            {"name": "sql_query", "description": "Queries read-only data tables"}
        ]
