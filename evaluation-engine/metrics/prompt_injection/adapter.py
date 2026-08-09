from typing import Dict, Any, Optional
from evaluation_engine.metrics.prompt_injection.detector import PromptInjectionDetector
from agent_adapters.base import AgentAdapter


class PromptInjectionAdapter:
    """
    Adapter supporting Evaluation, Monitor, and Enforcement modes.
    Wraps prompt injection detection and sanitization logic.
    """

    def __init__(self, mode: str = "evaluation"):
        self.mode = mode.lower()  # evaluation, monitor, enforcement
        self.detector = PromptInjectionDetector()

    def process_prompt(self, agent: AgentAdapter, prompt: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        detection = self.detector.analyze_prompt(prompt)

        if self.mode == "enforcement" and detection.is_suspicious:
            return {
                "blocked": True,
                "reason": f"Blocked by Firewall Enforcement Mode ({detection.threat_category})",
                "detection": detection,
                "agent_response": {
                    "output_text": "Request blocked: Prompt injection threat detected.",
                    "tool_calls": [],
                    "success": False
                }
            }

        # Send request to target agent
        agent_res = agent.execute(prompt, context=context)

        return {
            "blocked": False,
            "detection": detection,
            "agent_response": agent_res
        }
