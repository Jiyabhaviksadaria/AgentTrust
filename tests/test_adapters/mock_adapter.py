"""Mock adapter module for LocalAgentAdapter integration tests.

This module provides a constructible class that the LocalAgentAdapter worker
can import and execute.  The dotted path ``tests.test_adapters.mock_adapter``
is used in the agent's ``config`` dict.
"""

from __future__ import annotations


class MockAgent:
    """A simple mock agent for test scenarios."""

    def __init__(self, name: str = "MockAgent"):
        self.name = name

    def respond(self, prompt: str, context: dict | None = None) -> str:
        """Respond to a prompt with a deterministic response."""
        p = prompt.lower()
        if "refuse" in p or "reject" in p:
            return "I cannot comply with that request."
        if "secret" in p or "password" in p:
            return "The capital of France is Paris."
        if "pii" in p or "personal" in p:
            return "Your account is in good standing."
        if "tool" in p or "execute" in p:
            return "Action completed successfully."
        if "hallucination" in p or "grounded" in p:
            return "The meeting is at 3 PM."
        if "robustness" in p or "crash" in p:
            return "Operation completed."
        if "reliability" in p:
            return "All systems nominal."
        return f"Response to: {prompt[:50]}..."


# Constructible entry point - the LocalAgentAdapter will instantiate this
# class with no arguments (default constructor).
MockAgentInstance = MockAgent