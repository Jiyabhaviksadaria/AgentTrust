"""Temporary local agent module for worker smoke tests (deleted after use)."""


class EchoAgent:
    def __init__(self):
        self.calls = []

    def __call__(self, inp, ctx=None):
        self.calls.append((inp, ctx))
        return {"output_text": f"echo-agent:{inp}", "tool_calls": []}


def echo_function(inp, ctx=None):
    return {"output_text": f"echo-fn:{inp}", "tool_calls": []}


def run_agent(inp, ctx=None):
    """Smoke local agent entry point referenced by the Phase 2 integration test.

    Returns a deterministic, PII-free echo response so the privacy metric can
    process genuine local-agent output end to end.
    """
    return {"output_text": f"run-agent:{inp}", "tool_calls": []}
