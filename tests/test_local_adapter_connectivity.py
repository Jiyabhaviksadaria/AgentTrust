"""Deterministic unit tests for the LocalAgentAdapter.

Uses the in-process ``agent_func`` path for fast tests (no worker subprocess)
and the configured-module path for structured-output verification.
"""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import sys_import_patch  # noqa: F401
from agent_adapters.local.adapter import LocalAgentAdapter, WorkerTimeout, WorkerProcessError


class TestLocalAdapter(unittest.TestCase):
    def test_successful_local_execution(self):
        adapter = LocalAgentAdapter(
            agent_func=lambda text, ctx=None: {"output_text": f"echo:{text}", "tool_calls": []}
        )
        self.assertTrue(adapter.connect())
        res = adapter.execute("hello")
        self.assertTrue(res["success"])
        self.assertEqual(res["output_text"], "echo:hello")
        self.assertIsNone(res["error"])
        self.assertEqual(res["provider"], "local")

    def test_structured_output(self):
        adapter = LocalAgentAdapter(
            agent_func=lambda text, ctx=None: {
                "output_text": "done",
                "tool_calls": [{"name": "tool1", "arguments": {}}],
                "raw_response": {"ok": True},
            }
        )
        res = adapter.execute("x")
        self.assertTrue(res["success"])
        self.assertEqual(len(res["tool_calls"]), 1)
        self.assertEqual(res["tool_calls"][0]["name"], "tool1")

    def test_exception_handling(self):
        def failing(text, ctx=None):
            raise RuntimeError("boom")

        adapter = LocalAgentAdapter(agent_func=failing)
        res = adapter.execute("x")
        self.assertFalse(res["success"])
        self.assertIn("boom", res["error"])
        self.assertEqual(res["error_type"], "LocalExecutionError")

    def test_timeout_configuration(self):
        adapter = LocalAgentAdapter(
            agent_func=lambda text, ctx=None: {"output_text": "ok", "tool_calls": []},
            timeout=2.0,
        )
        self.assertEqual(adapter.timeout, 2.0)

    def test_health_check_structured(self):
        adapter = LocalAgentAdapter(
            agent_func=lambda text, ctx=None: {"output_text": "ok", "tool_calls": []}
        )
        health = adapter.health_check()
        self.assertTrue(health["healthy"])
        self.assertEqual(health["provider"], "local")
        adapter.disconnect()

    def test_health_check_unhealthy_no_module(self):
        adapter = LocalAgentAdapter()
        health = adapter.health_check()
        self.assertFalse(health["healthy"])
        self.assertIn("No module configured", health["error"])

    def test_metadata_no_credentials(self):
        adapter = LocalAgentAdapter(
            agent_func=lambda text, ctx=None: {"output_text": "ok", "tool_calls": []},
            config={"some_secret": "abc"},
        )
        meta = adapter.get_metadata()
        self.assertNotIn("some_secret", str(meta))

    def test_disconnect_idempotent(self):
        adapter = LocalAgentAdapter(
            agent_func=lambda text, ctx=None: {"output_text": "ok", "tool_calls": []}
        )
        adapter.disconnect()
        adapter.disconnect()  # should not raise
        adapter.cleanup()


if __name__ == "__main__":
    unittest.main()
