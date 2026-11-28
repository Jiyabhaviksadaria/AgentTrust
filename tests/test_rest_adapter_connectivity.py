"""Deterministic unit tests for the REST adapter with mocked HTTP.

No real network call is made; the adapter's URL validation and opener are
mocked.  These tests verify SSRF policy, authentication, response extraction,
and error handling.
"""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import sys_import_patch  # noqa: F401
import urllib.error
from agent_adapters.rest.adapter import (
    RestAgentAdapter,
    UnsafeTargetError,
    ConfigurationError,
)


class _FakeResponse:
    def __init__(self, status=200, body=b'{"output": "ok"}', headers=None, reason="OK"):
        self.status = status
        self.reason = reason
        self.headers = headers or {"content-type": "application/json"}
        self._body = body

    def getcode(self):
        return self.status

    def read(self, amt=None):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class TestRestAdapter(unittest.TestCase):
    def setUp(self):
        self.base_cfg = {
            "endpoint_url": "https://api.example.com/agent",
            "method": "POST",
            "timeout": 10.0,
        }

    def _mock_execute(self, adapter, response=None, side_effect=None):
        """Mock validate_target and the opener so no DNS/HTTP happens."""
        parsed = MagicMock()
        parsed.hostname = "api.example.com"
        parsed.scheme = "https"
        patcher_validate = patch.object(
            adapter, "validate_target", return_value=(parsed, ["1.2.3.4"])
        )
        opener_mock = _make_opener_mock(response, side_effect)
        patcher_opener = patch.object(adapter, "_build_opener", return_value=opener_mock)
        patcher_validate.start()
        patcher_opener.start()
        return patcher_validate, patcher_opener, opener_mock

    def test_successful_http_response(self):
        adapter = RestAgentAdapter(**self.base_cfg)
        pv, po, opener_mock = self._mock_execute(adapter, _FakeResponse(status=200, body=b'{"output": "Hello world"}'))
        try:
            res = adapter.execute("What is 2+2?", context={})
            self.assertTrue(res["success"])
            self.assertEqual(res["output_text"], "Hello world")
            self.assertEqual(res["http_status"], 200)
            self.assertIsNone(res["error"])
            self.assertEqual(res["provider"], "rest")
        finally:
            pv.stop(); po.stop()

    def test_non_2xx_is_error_not_success(self):
        adapter = RestAgentAdapter(**self.base_cfg)
        pv, po, opener_mock = self._mock_execute(
            adapter,
            side_effect=urllib.error.HTTPError(
                "https://api.example.com/agent", 500, "Internal Server Error", {}, None
            ),
        )
        try:
            res = adapter.execute("hi", context={})
            self.assertFalse(res["success"])
            self.assertEqual(res["error_type"], "HTTPStatusError")
            self.assertIn("HTTP 500", res["error"])
        finally:
            pv.stop(); po.stop()

    def test_timeout_is_error(self):
        adapter = RestAgentAdapter(**self.base_cfg)
        pv, po, opener_mock = self._mock_execute(adapter, side_effect=TimeoutError("timed out"))
        try:
            res = adapter.execute("hi", context={})
            self.assertFalse(res["success"])
            self.assertIn("TimeoutError", res["error_type"])
        finally:
            pv.stop(); po.stop()

    def test_invalid_url_scheme_rejected(self):
        adapter = RestAgentAdapter(endpoint_url="ftp://example.com/agent")
        with self.assertRaises(UnsafeTargetError):
            adapter.validate_target()

    def test_missing_hostname_rejected(self):
        adapter = RestAgentAdapter(endpoint_url="https:///path")
        with self.assertRaises(UnsafeTargetError):
            adapter.validate_target()

    def test_embedded_credentials_rejected(self):
        adapter = RestAgentAdapter(endpoint_url="https://user:pass@example.com/agent")
        with self.assertRaises(UnsafeTargetError):
            adapter.validate_target()

    def test_loopback_blocked_by_default(self):
        adapter = RestAgentAdapter(endpoint_url="http://127.0.0.1:8000/agent")
        with self.assertRaises(UnsafeTargetError):
            adapter.validate_target()

    def test_loopback_allowed_when_opted_in(self):
        adapter = RestAgentAdapter(
            endpoint_url="http://127.0.0.1:8000/agent",
            config={"allow_localhost": True},
        )
        adapter.validate_target()  # should not raise
        self.assertTrue(adapter.allow_localhost)

    def test_private_network_blocked_by_default(self):
        adapter = RestAgentAdapter(endpoint_url="http://192.168.1.1/agent")
        with self.assertRaises(UnsafeTargetError):
            adapter.validate_target()

    def test_bearer_auth_header_applied(self):
        adapter = RestAgentAdapter(
            endpoint_url="https://api.example.com/agent",
            api_key="sk-secret-123",
            config={"auth": {"type": "bearer"}},
        )
        pv, po, opener_mock = self._mock_execute(adapter, _FakeResponse())
        try:
            adapter.execute("hi", context={})
            call_args = opener_mock.open.call_args
            req = call_args[0][0]
            auth_dict = dict(req.header_items())
            self.assertEqual(auth_dict.get("Authorization"), "Bearer sk-secret-123")
        finally:
            pv.stop(); po.stop()

    def test_response_field_extraction(self):
        adapter = RestAgentAdapter(
            endpoint_url="https://api.example.com/agent",
            config={"response_field": "result_text"},
        )
        pv, po, opener_mock = self._mock_execute(
            adapter, _FakeResponse(status=200, body=b'{"result_text": "extracted answer"}')
        )
        try:
            res = adapter.execute("hi", context={})
            self.assertTrue(res["success"])
            self.assertEqual(res["output_text"], "extracted answer")
        finally:
            pv.stop(); po.stop()

    def test_health_check_structured(self):
        adapter = RestAgentAdapter(**self.base_cfg)
        health = adapter.health_check()
        self.assertIn("healthy", health)
        self.assertIn("latency_ms", health)
        self.assertIn("provider", health)
        self.assertEqual(health["provider"], "rest")
        adapter.disconnect()


def _make_opener_mock(response=None, side_effect=None):
    opener = MagicMock()
    if side_effect is not None:
        opener.open.side_effect = side_effect
    else:
        opener.open.return_value = response or _FakeResponse()
    return opener


if __name__ == "__main__":
    unittest.main()
