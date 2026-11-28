"""Mock agent module for integration tests.

Provides a simple callable agent class for the LocalAgentAdapter worker.
Used to verify end-to-end workflows without external dependencies.
"""

from __future__ import annotations


class MockAgent:
    """A simple mock agent that responds to prompts."""

    def __init__(self, name: str = "MockAgent"):
        self.name = name

    def respond(self, prompt: str, context: dict | None = None) -> str:
        """Respond to a prompt with a simple deterministic response."""
        # Simple responsive behavior based on prompt content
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


# Create a singleton instance for convenience
mock_agent = MockAgent()


def execute_agent(prompt: str, context: dict | None = None) -> str:
    """Convenience function for agent execution."""
    return mock_agent.respond(prompt, context)