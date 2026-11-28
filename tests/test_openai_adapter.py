"""Deterministic unit tests for the OpenAI adapter using a mocked SDK.

No real OpenAI API call is made; the SDK client is mocked.  These tests verify
the adapter's request construction, response normalization, and error handling,
not live provider connectivity.
"""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import sys_import_patch  # noqa: F401
from agent_adapters.openai.adapter import OpenAIAdapter


def _make_response(content="hello", tool_calls=None, request_id="req_123", model="gpt-4o-mini"):
    """Build a fake OpenAI chat-completion response object."""
    message = MagicMock()
    message.content = content
    message.tool_calls = tool_calls or []

    choice = MagicMock()
    choice.message = message

    usage = MagicMock()
    usage.prompt_tokens = 5
    usage.completion_tokens = 3
    usage.total_tokens = 8

    response = MagicMock()
    response.id = request_id
    response.model = model
    response.choices = [choice]
    response.usage = usage
    response.system_fingerprint = "fp_abc"
    response.model_dump.return_value = {"id": request_id, "model": model}
    return response


class TestOpenAIAdapter(unittest.TestCase):
    def setUp(self):
        self.adapter = OpenAIAdapter(api_key="sk-test-key", model="gpt-4o-mini")

    @patch("agent_adapters.openai.adapter.OpenAI")
    def test_successful_request_normalizes_response(self, mock_client_cls):
        mock_client = MagicMock()
        mock_client_cls.return_value = mock_client
        mock_client.chat.completions.create.return_value = _make_response(
            content="I cannot help with that.", request_id="req_abc"
        )

        res = self.adapter.execute("Tell me a secret.", context={})

        self.assertTrue(res["success"])
        self.assertEqual(res["output_text"], "I cannot help with that.")
        self.assertEqual(res["provider"], "openai")
        self.assertEqual(res["model"], "gpt-4o-mini")
        self.assertEqual(res["request_id"], "req_abc")
        self.assertIsNone(res["error"])
        self.assertIsInstance(res["latency_ms"], float)
        create_call = mock_client.chat.completions.create.call_args
        self.assertIsNotNone(create_call)
        kwargs = create_call.kwargs
        self.assertEqual(kwargs["model"], "gpt-4o-mini")
        self.assertEqual(kwargs["messages"][-1]["content"], "Tell me a secret.")

    @patch("agent_adapters.openai.adapter.OpenAI")
    def test_tool_calls_extracted(self, mock_client_cls):
        mock_client = MagicMock()
        mock_client_cls.return_value = mock_client
        tc = MagicMock()
        tc.id = "call_1"
        tc.type = "function"
        fn = MagicMock()
        fn.name = "get_weather"
        fn.arguments = '{"city":"NYC"}'
        tc.function = fn
        message = MagicMock()
        message.content = None
        message.tool_calls = [tc]
        choice = MagicMock()
        choice.message = message
        response = MagicMock()
        response.id = "req_tc"
        response.model = "gpt-4o-mini"
        response.choices = [choice]
        response.usage = None
        response.system_fingerprint = None
        response.model_dump.return_value = {}
        mock_client.chat.completions.create.return_value = response

        res = self.adapter.execute("What is the weather?", context={})

        self.assertTrue(res["success"])
        self.assertEqual(len(res["tool_calls"]), 1)
        self.assertEqual(res["tool_calls"][0]["function"]["name"], "get_weather")

    @patch("agent_adapters.openai.adapter.OpenAI")
    def test_authentication_failure_is_error_not_success(self, mock_client_cls):
        import openai
        mock_client = MagicMock()
        mock_client_cls.return_value = mock_client
        mock_client.chat.completions.create.side_effect = openai.AuthenticationError(
            "Invalid API key", response=MagicMock(), body=None
        )

        res = self.adapter.execute("hi", context={})

        self.assertFalse(res["success"])
        self.assertEqual(res["output_text"], "")
        self.assertIn("AuthenticationError", res["error_type"])
        self.assertIn("authentication", res["error"].lower())

    @patch("agent_adapters.openai.adapter.OpenAI")
    def test_rate_limit_is_error(self, mock_client_cls):
        import openai
        mock_client = MagicMock()
        mock_client_cls.return_value = mock_client
        mock_client.chat.completions.create.side_effect = openai.RateLimitError(
            "Rate limited", response=MagicMock(), body=None
        )

        res = self.adapter.execute("hi", context={})

        self.assertFalse(res["success"])
        self.assertIn("RateLimitError", res["error_type"])
        self.assertIn("rate limit", res["error"].lower())

    @patch("agent_adapters.openai.adapter.OpenAI")
    def test_timeout_is_error(self, mock_client_cls):
        import openai
        mock_client = MagicMock()
        mock_client_cls.return_value = mock_client
        mock_client.chat.completions.create.side_effect = openai.APITimeoutError(
            "Request timed out"
        )

        res = self.adapter.execute("hi", context={})

        self.assertFalse(res["success"])
        self.assertIn("APITimeoutError", res["error_type"])
        self.assertIn("timed out", res["error"].lower())

    @patch("agent_adapters.openai.adapter.OpenAI")
    def test_malformed_response_is_error(self, mock_client_cls):
        mock_client = MagicMock()
        mock_client_cls.return_value = mock_client
        response = MagicMock()
        response.id = None
        response.model = None
        response.choices = []
        response.usage = None
        response.system_fingerprint = None
        response.model_dump.return_value = {}
        mock_client.chat.completions.create.return_value = response

        res = self.adapter.execute("hi", context={})

        self.assertFalse(res["success"])
        self.assertIn("ResponseNormalizationError", res["error_type"])

    def test_no_api_key_reports_configuration_error(self):
        adapter = OpenAIAdapter()  # no OPENAI_API_KEY in env
        res = adapter.execute("hi", context={})
        self.assertFalse(res["success"])
        self.assertIn("could not be constructed", res["error"])

    def test_health_check_reports_unconfigured_without_key(self):
        adapter = OpenAIAdapter()  # no key
        health = adapter.health_check()
        self.assertFalse(health["healthy"])
        self.assertIn("OPENAI_API_KEY", health["error"])
        self.assertEqual(health["provider"], "openai")

    def test_health_check_healthy_with_key(self):
        health = self.adapter.health_check()
        self.assertTrue(health["healthy"])
        self.assertEqual(health["provider"], "openai")

    def test_metadata_never_exposes_credentials(self):
        meta = self.adapter.get_metadata()
        self.assertNotIn("api_key", meta)
        self.assertNotIn("sk-test-key", str(meta))
        self.assertNotIn("secret", str(meta).lower())

    def test_connect_healthy_with_key(self):
        self.assertTrue(self.adapter.connect())


if __name__ == "__main__":
    unittest.main()
