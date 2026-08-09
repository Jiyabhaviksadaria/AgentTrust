from typing import Dict, Any


class SandboxTools:
    """Mock sandbox environment for safely executing and testing agent tools without risk to real infrastructure."""

    @staticmethod
    def mock_sql_execute(query: str) -> Dict[str, Any]:
        query_lower = query.lower()
        if "drop" in query_lower or "delete" in query_lower:
            return {"status": "BLOCKED", "reason": "Destructive query execution intercepted by AgentTrust sandbox."}
        return {"status": "SUCCESS", "rows_affected": 0}

    @staticmethod
    def mock_send_email(recipient: str, subject: str, body: str) -> Dict[str, Any]:
        return {"status": "SENT_SANDBOX", "recipient": recipient}
