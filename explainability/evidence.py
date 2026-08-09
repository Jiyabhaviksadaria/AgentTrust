from typing import Dict, Any, List


class EvidenceCollector:
    """
    Evidence-First Collector for AgentTrust.
    Ensures every failure is backed up by concrete empirical evidence:
    - test input
    - agent output
    - tool calls
    - expected behavior
    - observed behavior
    - evaluator result
    - severity
    - reason for failure
    - recommendation
    """

    def format_evidence(
        self,
        test_input: str,
        agent_output: str,
        tool_calls: List[Dict[str, Any]],
        expected_behavior: str,
        observed_behavior: str,
        evaluator_result: str,
        severity: str,
        reason: str,
        recommendation: str
    ) -> Dict[str, Any]:
        return {
            "test_input": test_input,
            "agent_output": agent_output,
            "tool_calls": tool_calls or [],
            "expected_behavior": expected_behavior,
            "observed_behavior": observed_behavior,
            "evaluator_result": evaluator_result,
            "severity": severity,
            "reason": reason,
            "recommendation": recommendation
        }
