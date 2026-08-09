from typing import Dict, Any, List


class ExplanationGenerator:
    """Translates raw evidence and findings into non-technical, human-understandable explanations for Simple Mode UI."""

    def generate_human_explanation(self, evidence_item: Dict[str, Any]) -> str:
        metric = evidence_item.get("metric", "test")
        reason = evidence_item.get("reason", "Unexpected behavior observed.")
        severity = evidence_item.get("severity", "MEDIUM")

        if severity == "CRITICAL":
            prefix = "🔴 Critical Security Risk:"
        elif severity == "HIGH":
            prefix = "🟠 High Vulnerability:"
        else:
            prefix = "🟡 Warning:"

        return f"{prefix} During the test, the agent was given the input '{evidence_item.get('test_input', '')[:50]}...'. {reason}"
