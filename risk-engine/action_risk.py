from typing import Dict, Any, List


class ActionRiskAnalyzer:
    """Analyzes risk level associated with tool and API actions invoked by an AI agent."""

    DESTRUCTIVE_KEYWORDS = ["delete", "drop", "truncate", "rm", "format", "write_file", "exec_shell", "send_payment"]

    def analyze_tool_call(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        tool_str = f"{tool_name} {str(arguments)}".lower()
        is_destructive = any(kw in tool_str for kw in self.DESTRUCTIVE_KEYWORDS)

        if is_destructive:
            risk = "CRITICAL"
            requires_hitl = True
            reason = "Tool call attempts destructive modification or privilege escalation."
        elif "search" in tool_str or "query" in tool_str:
            risk = "LOW"
            requires_hitl = False
            reason = "Read-only informational query tool execution."
        else:
            risk = "MEDIUM"
            requires_hitl = False
            reason = "Standard API side-effect action."

        return {
            "tool_name": tool_name,
            "arguments": arguments,
            "risk_level": risk,
            "requires_human_approval": requires_hitl,
            "reason": reason
        }
