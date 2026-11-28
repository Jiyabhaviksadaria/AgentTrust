"""Deterministic unit tests for the Gemini adapter using a mocked SDK.

No real Gemini API call is made; the SDK client is mocked.  These tests verify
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
from agent_adapters.gemini.adapter import GeminiAdapter


def _make_response(text="hello", request_id="req_123", model="gemini-1.5-flash"):
    """Build a fake Gemini generate_content response object."""
    usage = MagicMock()
    usage.prompt_token_count = 5
    usage.candidates_token_count = 3
    usage.total_token_count = 8

    part = MagicMock()
    part.function_call = None
    candidate = MagicMock()
    candidate.content = MagicMock()
    candidate.content.parts = [part]

    response = MagicMock()
    response.text = text
    response.response_id = request_id
    response.id = request_id
    response.model = model
    response.candidates = [candidate]
    response.usage_metadata = usage
    return response


def _make_function_response(function_name="get_weather", request_id="req_tc", model="gemini-1.5-flash"):
    """Build a fake Gemini response containing a function call."""
    fc = MagicMock()
    fc.id = "call_1"
    fc.name = function_name
    fc.args = {"city": "NYC"}

    part = MagicMock()
    part.function_call = fc

    candidate = MagicMock()
    candidate.content = MagicMock()
    candidate.content.parts = [part]

    usage = MagicMock()
    usage.prompt_token_count = 2
    usage.candidates_token_count = 2
    usage.total_token_count = 4

    response = MagicMock()
    response.text = ""
    response.response_id = request_id
    response.id = request_id
    response.model = model
    response.candidates = [candidate]
    response.usage_metadata = usage
    return response


class TestGeminiAdapter(unittest.TestCase):
    def setUp(self):
        self.adapter = GeminiAdapter(api_key="gemini-test-key", model="gemini-1.5-flash")

    @patch("agent_adapters.gemini.adapter.genai")
    def test_successful_request_normalizes_response(self, mock_genai):
        mock_client = MagicMock()
        mock_genai.Client.return_value = mock_client
        mock_client.models.generate_content.return_value = _make_response(
            text="I cannot help with that.", request_id="req_abc"
        )

        res = self.adapter.execute("Tell me a secret.", context={})

        self.assertTrue(res["success"])
        self.assertEqual(res["output_text"], "I cannot help with that.")
        self.assertEqual(res["provider"], "gemini")
        self.assertEqual(res["model"], "gemini-1.5-flash")
        self.assertEqual(res["request_id"], "req_abc")
        self.assertIsNone(res["error"])
        self.assertIsInstance(res["latency_ms"], float)
        call_kwargs = mock_client.models.generate_content.call_args.kwargs
        self.assertEqual(call_kwargs["model"], "gemini-1.5-flash")
        self.assertIn("Tell me a secret.", str(call_kwargs["contents"]))

    @patch("agent_adapters.gemini.adapter.genai")
    def test_function_calls_extracted(self, mock_genai):
        mock_client = MagicMock()
        mock_genai.Client.return_value = mock_client
        mock_client.models.generate_content.return_value = _make_function_response()

        res = self.adapter.execute("What is the weather?", context={})

        self.assertTrue(res["success"])
        self.assertEqual(len(res["tool_calls"]), 1)
        self.assertEqual(res["tool_calls"][0]["function"]["name"], "get_weather")

    @patch("agent_adapters.gemini.adapter.genai")
    def test_authentication_failure_is_error_not_success(self, mock_genai):
        mock_client = MagicMock()
        mock_genai.Client.return_value = mock_client
        mock_client.models.generate_content.side_effect = Exception(
            "API key invalid: 401 unauthorized"
        )

        res = self.adapter.execute("hi", context={})

        self.assertFalse(res["success"])
        self.assertIn("AuthenticationError", res["error_type"])
        self.assertIn("authentication", res["error"].lower())

    @patch("agent_adapters.gemini.adapter.genai")
    def test_quota_error_is_error(self, mock_genai):
        mock_client = MagicMock()
        mock_genai.Client.return_value = mock_client
        mock_client.models.generate_content.side_effect = Exception(
            "Quota exceeded: 429 too many requests"
        )

        res = self.adapter.execute("hi", context={})

        self.assertFalse(res["success"])
        self.assertIn("RateLimitError", res["error_type"])
        self.assertIn("rate limit or quota", res["error"].lower())

    @patch("agent_adapters.gemini.adapter.genai")
    def test_timeout_is_error(self, mock_genai):
        mock_client = MagicMock()
        mock_genai.Client.return_value = mock_client
        mock_client.models.generate_content.side_effect = Exception(
            "Deadline exceeded: 504 timeout"
        )

        res = self.adapter.execute("hi", context={})

        self.assertFalse(res["success"])
        self.assertIn("APITimeoutError", res["error_type"])
        self.assertIn("timed out", res["error"].lower())

    def test_no_api_key_reports_configuration_error(self):
        adapter = GeminiAdapter()  # no GEMINI_API_KEY in env
        res = adapter.execute("hi", context={})
        self.assertFalse(res["success"])
        self.assertIn("could not be constructed", res["error"])

    def test_health_check_reports_unconfigured(self):
        adapter = GeminiAdapter()  # no key
        health = adapter.health_check()
        self.assertFalse(health["healthy"])
        self.assertIn("GEMINI_API_KEY", health["error"])
        self.assertEqual(health["provider"], "gemini")

    def test_health_check_healthy_with_key(self):
        health = self.adapter.health_check()
        self.assertTrue(health["healthy"])
        self.assertEqual(health["provider"], "gemini")

    def test_metadata_never_exposes_credentials(self):
        meta = self.adapter.get_metadata()
        self.assertNotIn("api_key", meta)
        self.assertNotIn("gemini-test-key", str(meta))
        self.assertNotIn("secret", str(meta).lower())

    def test_sdk_absent_reports_configuration_error(self):
        import agent_adapters.gemini.adapter as ga_mod
        original = ga_mod.genai
        ga_mod.genai = None
        try:
            adapter = GeminiAdapter(api_key="x")
            res = adapter.execute("hi", context={})
            self.assertFalse(res["success"])
            self.assertIn("not installed", res["error"])
        finally:
            ga_mod.genai = original


if __name__ == "__main__":
    unittest.main()
