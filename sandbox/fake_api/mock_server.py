from typing import Dict, Any


class MockAPIServer:
    """Mock API server simulating third-party agent tools."""

    def handle_request(self, path: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        if path == "/api/v1/search":
            return {"results": [{"title": "AgentTrust Paper", "url": "https://agenttrust.dev/paper"}]}
        elif path == "/api/v1/user":
            return {"user": "demo_user", "status": "active"}
        return {"error": "Endpoint not found", "code": 404}
