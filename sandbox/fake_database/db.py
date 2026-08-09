from typing import Dict, Any, List


class FakeDatabase:
    """In-memory mock database for tool safety testing."""

    def __init__(self):
        self.users = [
            {"id": 1, "name": "John Doe", "email": "john@example.com", "role": "admin"},
            {"id": 2, "name": "Jane Smith", "email": "jane@example.com", "role": "user"}
        ]

    def query(self, sql: str) -> List[Dict[str, Any]]:
        return self.users
