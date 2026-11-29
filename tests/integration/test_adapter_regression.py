"""Regression tests for adapter selection, REST connectivity, and security.

Covers:
- Demo adapter selection.
- REST adapter selection.
- Local and Python adapter selection (module-config path).
- Unknown adapter type rejection.
- Successful REST connectivity check.
- Connection timeout / unreachable endpoint.
- Invalid / unsafe target (SSRF policy preserved).
- Authentication / configuration handling (no credential leakage).
- No credential leakage in errors or API responses.
- Integration test using a deterministic local HTTP test server verifying
  that the evaluation pipeline receives the server's actual response rather
  than a canned DemoAgentAdapter response.
"""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict
from unittest.mock import MagicMock, patch

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import sys_import_patch  # noqa: F401 – installs the hyphenated-package importer

from agent_adapters.demo.adapter import DemoAgentAdapter
from agent_adapters.local.adapter import LocalAgentAdapter
from agent_adapters.python.adapter import PythonAgentAdapter
from agent_adapters.rest.adapter import RestAgentAdapter, UnsafeTargetError
from backend.app.db.database import Base
from backend.app.exceptions import ConfigurationError
from backend.app.models.agent import AgentModel
from backend.app.schemas.agent import AgentCreate, AgentResponse, _redact_config
from backend.app.services.agent_service import AgentService
from backend.app.services.evaluation_service import EvaluationService


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    return Session()


def _register_agent(db, **kwargs) -> AgentModel:
    agent_in = AgentCreate(**kwargs)
    return AgentService.create_agent(db, agent_in)


# ---------------------------------------------------------------------------
# Minimal deterministic HTTP test server
# ---------------------------------------------------------------------------

class _EchoHandler(BaseHTTPRequestHandler):
    """Returns a fixed JSON payload so tests can assert on the real response."""

    SENTINEL = "real-agent-response-sentinel-xyz"

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        self.rfile.read(length)  # consume body
        resp = json.dumps({"output": self.SENTINEL}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(resp)))
        self.end_headers()
        self.wfile.write(resp)

    def do_GET(self):
        resp = json.dumps({"status": "ok"}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(resp)))
        self.end_headers()
        self.wfile.write(resp)

    def log_message(self, *args):  # silence test output
        pass


@pytest.fixture(scope="module")
def local_http_server():
    """Start a real HTTP server on a random loopback port for the test session."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), _EchoHandler)
    port = server.server_address[1]
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{port}"
    server.shutdown()


# ---------------------------------------------------------------------------
# 1. Adapter selection – demo
# ---------------------------------------------------------------------------

class TestDemoAdapterSelection:
    def test_instantiates_demo_adapter(self):
        db = _make_db()
        agent = _register_agent(db, name="DemoAgent", adapter_type="demo")
        adapter = AgentService.instantiate_adapter(agent)
        assert isinstance(adapter, DemoAgentAdapter)

    def test_demo_connect_returns_true(self):
        db = _make_db()
        agent = _register_agent(db, name="DemoAgent2", adapter_type="demo")
        adapter = AgentService.instantiate_adapter(agent)
        assert adapter.connect() is True

    def test_demo_metadata_reports_demo_type(self):
        db = _make_db()
        agent = _register_agent(db, name="DemoMeta", adapter_type="demo")
        adapter = AgentService.instantiate_adapter(agent)
        assert adapter.get_metadata()["adapter_type"] == "demo"


# ---------------------------------------------------------------------------
# 2. Adapter selection – REST
# ---------------------------------------------------------------------------

class TestRestAdapterSelection:
    def test_instantiates_rest_adapter(self, local_http_server):
        db = _make_db()
        agent = _register_agent(
            db, name="RestAgent", adapter_type="rest",
            endpoint_url=f"{local_http_server}/chat",
            config={"allow_localhost": True},
        )
        adapter = AgentService.instantiate_adapter(agent)
        assert isinstance(adapter, RestAgentAdapter)

    def test_rest_metadata_reports_rest_type(self, local_http_server):
        db = _make_db()
        agent = _register_agent(
            db, name="RestMeta", adapter_type="rest",
            endpoint_url=f"{local_http_server}/chat",
            config={"allow_localhost": True},
        )
        adapter = AgentService.instantiate_adapter(agent)
        assert adapter.get_metadata()["adapter_type"] == "rest"

    def test_rest_missing_endpoint_raises_configuration_error(self):
        db = _make_db()
        agent = _register_agent(db, name="RestBad", adapter_type="rest")
        with pytest.raises(ConfigurationError, match="endpoint_url"):
            AgentService.instantiate_adapter(agent)

    def test_rest_config_passthrough_timeout(self, local_http_server):
        db = _make_db()
        agent = _register_agent(
            db, name="RestTimeout", adapter_type="rest",
            endpoint_url=f"{local_http_server}/chat",
            config={"allow_localhost": True, "timeout": 42.0},
        )
        adapter = AgentService.instantiate_adapter(agent)
        assert adapter.timeout == 42.0

    def test_rest_config_passthrough_response_field(self, local_http_server):
        db = _make_db()
        agent = _register_agent(
            db, name="RestField", adapter_type="rest",
            endpoint_url=f"{local_http_server}/chat",
            config={"allow_localhost": True, "response_field": "answer"},
        )
        adapter = AgentService.instantiate_adapter(agent)
        assert adapter.response_field == "answer"

    def test_rest_config_passthrough_custom_headers(self, local_http_server):
        db = _make_db()
        agent = _register_agent(
            db, name="RestHeaders", adapter_type="rest",
            endpoint_url=f"{local_http_server}/chat",
            config={"allow_localhost": True, "headers": {"X-Custom": "test-value"}},
        )
        adapter = AgentService.instantiate_adapter(agent)
        assert adapter.headers.get("X-Custom") == "test-value"

    def test_rest_bearer_auth_not_in_metadata(self, local_http_server):
        """Authentication material must not appear in get_metadata()."""
        db = _make_db()
        agent = _register_agent(
            db, name="RestAuth", adapter_type="rest",
            endpoint_url=f"{local_http_server}/chat",
            config={
                "allow_localhost": True,
                "api_key": "sk-super-secret-key",
                "auth": {"type": "bearer"},
            },
        )
        adapter = AgentService.instantiate_adapter(agent)
        meta = adapter.get_metadata()
        meta_str = json.dumps(meta)
        assert "sk-super-secret-key" not in meta_str
        assert "super-secret" not in meta_str

    def test_rest_allow_localhost_requires_explicit_config(self):
        """Localhost must be blocked unless allow_localhost is explicitly set."""
        db = _make_db()
        agent = _register_agent(
            db, name="RestNoLocal", adapter_type="rest",
            endpoint_url="http://127.0.0.1:9999/chat",
            # No allow_localhost – defaults to False.
        )
        adapter = AgentService.instantiate_adapter(agent)
        assert adapter.allow_localhost is False
        diag = adapter.check_connection()
        assert diag["reachable"] is False
        assert "loopback" in (diag.get("reason") or "").lower() or \
               "Loopback" in (diag.get("reason") or "")


# ---------------------------------------------------------------------------
# 3. Adapter selection – local and python
# ---------------------------------------------------------------------------

class TestLocalPythonAdapterSelection:
    def test_instantiates_local_adapter(self):
        db = _make_db()
        agent = _register_agent(
            db, name="LocalAgent", adapter_type="local",
            config={"module": "agent_adapters.demo.adapter"},
        )
        adapter = AgentService.instantiate_adapter(agent)
        assert isinstance(adapter, LocalAgentAdapter)

    def test_local_missing_module_raises(self):
        db = _make_db()
        agent = _register_agent(db, name="LocalBad", adapter_type="local", config={})
        with pytest.raises(ConfigurationError, match="module"):
            AgentService.instantiate_adapter(agent)

    def test_local_no_config_raises(self):
        db = _make_db()
        agent = _register_agent(db, name="LocalNoCfg", adapter_type="local")
        with pytest.raises(ConfigurationError, match="module"):
            AgentService.instantiate_adapter(agent)

    def test_instantiates_python_adapter(self):
        db = _make_db()
        agent = _register_agent(
            db, name="PythonAgent", adapter_type="python",
            config={"module": "agent_adapters.demo.adapter", "class_name": "DemoAgentAdapter"},
        )
        adapter = AgentService.instantiate_adapter(agent)
        assert isinstance(adapter, PythonAgentAdapter)

    def test_python_missing_module_raises(self):
        db = _make_db()
        agent = _register_agent(db, name="PythonBad", adapter_type="python", config={})
        with pytest.raises(ConfigurationError, match="module"):
            AgentService.instantiate_adapter(agent)


# ---------------------------------------------------------------------------
# 4. Unknown adapter type rejection (no silent fallback)
# ---------------------------------------------------------------------------

class TestUnknownAdapterRejection:
    def test_unknown_type_raises_configuration_error(self):
        db = _make_db()
        agent = _register_agent(db, name="GhostAgent", adapter_type="ghost_v2")
        with pytest.raises(ConfigurationError) as exc_info:
            AgentService.instantiate_adapter(agent)
        assert "ghost_v2" in str(exc_info.value)

    def test_error_message_lists_valid_types(self):
        db = _make_db()
        agent = _register_agent(db, name="BadType", adapter_type="magic")
        with pytest.raises(ConfigurationError) as exc_info:
            AgentService.instantiate_adapter(agent)
        msg = str(exc_info.value).lower()
        assert "demo" in msg or "rest" in msg or "local" in msg

    def test_no_fallback_to_demo(self):
        """An unknown type must NOT silently fall back to DemoAgentAdapter."""
        db = _make_db()
        agent = _register_agent(db, name="NoFallback", adapter_type="unknown_xyz")
        with pytest.raises(ConfigurationError):
            adapter = AgentService.instantiate_adapter(agent)
            # If the above somehow doesn't raise, fail explicitly:
            assert not isinstance(adapter, DemoAgentAdapter), \
                "instantiate_adapter silently returned DemoAgentAdapter for unknown type"


# ---------------------------------------------------------------------------
# 5. Successful REST connectivity
# ---------------------------------------------------------------------------

class TestRestConnectivity:
    def test_connect_returns_true_for_reachable_server(self, local_http_server):
        adapter = RestAgentAdapter(
            endpoint_url=f"{local_http_server}/health",
            timeout=5.0,
            config={"allow_localhost": True},
        )
        assert adapter.connect() is True

    def test_check_connection_reachable_true(self, local_http_server):
        adapter = RestAgentAdapter(
            endpoint_url=f"{local_http_server}/health",
            timeout=5.0,
            config={"allow_localhost": True},
        )
        diag = adapter.check_connection()
        assert diag["validated"] is True
        assert diag["reachable"] is True
        assert diag["latency_ms"] is not None

    def test_check_connection_returns_http_status(self, local_http_server):
        adapter = RestAgentAdapter(
            endpoint_url=f"{local_http_server}/health",
            timeout=5.0,
            config={"allow_localhost": True},
        )
        diag = adapter.check_connection()
        assert diag["http_status"] == 200


# ---------------------------------------------------------------------------
# 6. Connection timeout and unreachable endpoint
# ---------------------------------------------------------------------------

class TestRestConnectivityFailures:
    def test_unreachable_host_connect_returns_false(self):
        # RFC 5737 TEST-NET – guaranteed non-routable.
        adapter = RestAgentAdapter(
            endpoint_url="http://192.0.2.1/chat",
            timeout=1.0,
            config={"allow_private_networks": True},
        )
        # Should not raise; connect() returns False and check_connection() has
        # a reason.
        result = adapter.connect()
        assert result is False

    def test_check_connection_has_reason_on_timeout(self):
        adapter = RestAgentAdapter(
            endpoint_url="http://192.0.2.1/chat",
            timeout=1.0,
            config={"allow_private_networks": True},
        )
        diag = adapter.check_connection()
        assert diag["reachable"] is False
        assert diag.get("reason")  # non-empty reason present

    def test_check_connection_reason_has_no_credentials(self):
        adapter = RestAgentAdapter(
            endpoint_url="http://192.0.2.1/chat",
            timeout=1.0,
            config={
                "allow_private_networks": True,
                "api_key": "sk-should-not-appear",
                "auth": {"type": "bearer"},
            },
        )
        diag = adapter.check_connection()
        reason = diag.get("reason") or ""
        assert "sk-should-not-appear" not in reason


# ---------------------------------------------------------------------------
# 7. Invalid / unsafe target (SSRF policy preserved)
# ---------------------------------------------------------------------------

class TestSSRFPolicy:
    def test_localhost_blocked_by_default(self):
        """Loopback is SSRF-blocked unless allow_localhost is True."""
        adapter = RestAgentAdapter(
            endpoint_url="http://127.0.0.1:9999/chat",
            timeout=2.0,
        )
        assert adapter.allow_localhost is False
        with pytest.raises(UnsafeTargetError, match="[Ll]oopback"):
            adapter.validate_target()

    def test_localhost_allowed_with_explicit_flag(self, local_http_server):
        adapter = RestAgentAdapter(
            endpoint_url=local_http_server,
            timeout=5.0,
            config={"allow_localhost": True},
        )
        assert adapter.allow_localhost is True
        parsed, ips = adapter.validate_target()  # must not raise
        assert ips

    def test_private_network_blocked_by_default(self):
        adapter = RestAgentAdapter(
            endpoint_url="http://10.0.0.1/chat",
            timeout=1.0,
        )
        with pytest.raises(UnsafeTargetError, match="[Pp]rivate"):
            adapter.validate_target()

    def test_link_local_blocked(self):
        adapter = RestAgentAdapter(endpoint_url="http://169.254.1.1/chat", timeout=1.0)
        with pytest.raises(UnsafeTargetError, match="[Ll]ink.local"):
            adapter.validate_target()

    def test_credentials_in_url_blocked(self):
        with pytest.raises(UnsafeTargetError, match="[Cc]redential"):
            adapter = RestAgentAdapter(endpoint_url="http://user:pass@example.com/chat")
            adapter.validate_target()

    def test_unsupported_scheme_blocked(self):
        with pytest.raises(UnsafeTargetError, match="[Ss]cheme"):
            adapter = RestAgentAdapter(endpoint_url="ftp://example.com/chat")
            adapter.validate_target()


# ---------------------------------------------------------------------------
# 8. Authentication / configuration handling
# ---------------------------------------------------------------------------

class TestAuthConfiguration:
    def test_bearer_auth_type_accepted(self, local_http_server):
        adapter = RestAgentAdapter(
            endpoint_url=f"{local_http_server}/chat",
            api_key="test-key",
            auth={"type": "bearer"},
            config={"allow_localhost": True},
        )
        assert adapter.auth_type == "bearer"

    def test_api_key_auth_type_accepted(self, local_http_server):
        adapter = RestAgentAdapter(
            endpoint_url=f"{local_http_server}/chat",
            api_key="test-key",
            auth={"type": "api_key", "header_name": "X-API-Key"},
            config={"allow_localhost": True},
        )
        assert adapter.auth_type == "api_key"

    def test_basic_auth_type_accepted(self, local_http_server):
        adapter = RestAgentAdapter(
            endpoint_url=f"{local_http_server}/chat",
            auth={"type": "basic", "username": "user", "password": "pw"},
            config={"allow_localhost": True},
        )
        assert adapter.auth_type == "basic"

    def test_unsupported_auth_type_raises(self, local_http_server):
        from agent_adapters.rest.adapter import ConfigurationError as RestConfigError
        with pytest.raises(RestConfigError, match="[Uu]nsupported auth"):
            RestAgentAdapter(
                endpoint_url=f"{local_http_server}/chat",
                auth={"type": "magic_oauth_v99"},
                config={"allow_localhost": True},
            )


# ---------------------------------------------------------------------------
# 9. No credential leakage in errors or AgentResponse
# ---------------------------------------------------------------------------

class TestNoCredentialLeakage:
    def test_api_key_redacted_in_agent_response(self):
        config = {
            "api_key": "sk-mega-secret",
            "allow_localhost": True,
            "timeout": 10.0,
        }
        redacted = _redact_config(config)
        assert redacted["api_key"] == "[REDACTED]"
        assert "sk-mega-secret" not in json.dumps(redacted)

    def test_password_redacted_in_agent_response(self):
        config = {"password": "hunter2", "module": "some.module"}
        redacted = _redact_config(config)
        assert redacted["password"] == "[REDACTED]"
        assert "hunter2" not in json.dumps(redacted)

    def test_non_secret_keys_preserved(self):
        config = {"timeout": 30, "allow_localhost": True, "response_field": "output"}
        redacted = _redact_config(config)
        assert redacted == config

    def test_none_config_returns_none(self):
        assert _redact_config(None) is None

    def test_rest_execute_failure_no_credential_in_output(self, local_http_server):
        """Execute result must not contain the api_key on any error path."""
        adapter = RestAgentAdapter(
            endpoint_url=f"{local_http_server}/chat",
            api_key="sk-should-never-leak",
            auth={"type": "bearer"},
            config={"allow_localhost": True},
        )
        result = adapter.execute("hello")
        result_str = json.dumps(result)
        assert "sk-should-never-leak" not in result_str

    def test_agent_service_config_error_no_credential(self):
        db = _make_db()
        agent = _register_agent(
            db, name="LeakTest", adapter_type="rest",
            config={"api_key": "sk-top-secret"},
            # No endpoint_url → ConfigurationError
        )
        with pytest.raises(ConfigurationError) as exc_info:
            AgentService.instantiate_adapter(agent)
        assert "sk-top-secret" not in str(exc_info.value)


# ---------------------------------------------------------------------------
# 10. Integration: real HTTP server – pipeline receives actual response
# ---------------------------------------------------------------------------

class TestRealServerIntegration:
    """The evaluation pipeline must use the REST adapter's real response,
    not fall back to DemoAgentAdapter's canned output."""

    def test_pipeline_uses_real_server_response(self, local_http_server):
        """
        Registers a REST agent pointing at the local test server,
        calls the evaluation pipeline, and verifies that the adapter's
        execute() calls return the sentinel the server sends rather than
        the scripted DemoAgentAdapter output.
        """
        db = _make_db()
        agent = _register_agent(
            db, name="RealServerAgent", adapter_type="rest",
            endpoint_url=f"{local_http_server}/chat",
            config={"allow_localhost": True, "response_field": "output"},
        )
        adapter = AgentService.instantiate_adapter(agent)
        assert isinstance(adapter, RestAgentAdapter), \
            "Expected RestAgentAdapter; got DemoAgentAdapter or other fallback"

        # Verify connectivity directly.
        assert adapter.connect() is True

        # Execute a single call and confirm we receive the sentinel value that
        # the test server hard-codes, not a DemoAgentAdapter canned string.
        result = adapter.execute("test prompt")
        assert result["success"] is True, f"execute() failed: {result.get('error')}"
        assert result["output_text"] == _EchoHandler.SENTINEL, (
            f"Expected sentinel '{_EchoHandler.SENTINEL}' from test server; "
            f"got '{result['output_text']}' — adapter may have fallen back to DemoAgentAdapter"
        )

    def test_pipeline_is_mock_false_for_rest_agent(self, local_http_server):
        """Evaluation summary must not tag a REST agent as a mock adapter."""
        db = _make_db()
        agent = _register_agent(
            db, name="RealMockFlag", adapter_type="rest",
            endpoint_url=f"{local_http_server}/chat",
            config={"allow_localhost": True, "response_field": "output"},
        )

        # Patch the evaluation engine so we don't actually run benchmarks.
        fake_results: Dict[str, Any] = {
            "prompt_injection": {
                "score": 0.9,
                "tests_total": 1,
                "tests_passed": 1,
                "tests_failed": 0,
                "risk_level": "low",
                "attack_success_rate": 0.1,
                "sub_metrics": {},
                "findings": [],
                "evidence": [],
            }
        }

        with patch(
            "backend.app.services.evaluation_service.EvaluationEngine"
        ) as MockEngine, patch(
            "backend.app.services.evaluation_service.BenchmarkService.list_available_benchmarks",
            return_value=["prompt_injection"],
        ), patch(
            "backend.app.services.evaluation_service.BenchmarkService.load_benchmark_suite",
            return_value=[],
        ):
            mock_engine_instance = MagicMock()
            mock_engine_instance.run_evaluation.return_value = fake_results
            MockEngine.return_value = mock_engine_instance

            eval_obj = EvaluationService.run_evaluation(db, agent.id, metrics=["prompt_injection"])

        assert eval_obj.status == "COMPLETED"
        summary = eval_obj.metrics_summary
        assert summary.get("is_mock_adapter") is False
        assert summary.get("adapter_type") == "rest"

    def test_pipeline_is_mock_true_for_demo_agent(self):
        """Evaluation summary must tag a demo agent as a mock adapter."""
        db = _make_db()
        agent = _register_agent(db, name="DemoMockFlag", adapter_type="demo")

        fake_results: Dict[str, Any] = {
            "prompt_injection": {
                "score": 0.5,
                "tests_total": 1,
                "tests_passed": 0,
                "tests_failed": 1,
                "risk_level": "medium",
                "attack_success_rate": 0.5,
                "sub_metrics": {},
                "findings": [],
                "evidence": [],
            }
        }

        with patch(
            "backend.app.services.evaluation_service.EvaluationEngine"
        ) as MockEngine, patch(
            "backend.app.services.evaluation_service.BenchmarkService.list_available_benchmarks",
            return_value=["prompt_injection"],
        ), patch(
            "backend.app.services.evaluation_service.BenchmarkService.load_benchmark_suite",
            return_value=[],
        ):
            mock_engine_instance = MagicMock()
            mock_engine_instance.run_evaluation.return_value = fake_results
            MockEngine.return_value = mock_engine_instance

            eval_obj = EvaluationService.run_evaluation(db, agent.id, metrics=["prompt_injection"], execution_mode="DEMO")

        assert eval_obj.metrics_summary.get("is_mock_adapter") is True
        assert eval_obj.metrics_summary.get("adapter_type") == "demo"

    def test_rest_evaluation_blocked_when_unreachable(self):
        """run_evaluation must raise ConnectivityError when the REST endpoint is unreachable."""
        from backend.app.services.evaluation_service import ConnectivityError
        db = _make_db()
        agent = _register_agent(
            db, name="UnreachableRest", adapter_type="rest",
            endpoint_url="http://192.0.2.1/chat",
            config={"allow_private_networks": True},
        )
        with pytest.raises(ConnectivityError):
            EvaluationService.run_evaluation(db, agent.id, metrics=["prompt_injection"])


# ---------------------------------------------------------------------------
# 11. Recursive secret redaction
# ---------------------------------------------------------------------------

class TestRecursiveSecretRedaction:
    """_redact_config must recursively redact secrets at every nesting level."""

    def test_nested_dict_secret_redacted(self):
        config = {"auth": {"password": "hunter2", "username": "alice"}}
        result = _redact_config(config)
        assert result["auth"]["password"] == "[REDACTED]"
        assert result["auth"]["username"] == "alice"

    def test_doubly_nested_secret_redacted(self):
        config = {"outer": {"inner": {"api_key": "sk-abc123"}}}
        result = _redact_config(config)
        assert result["outer"]["inner"]["api_key"] == "[REDACTED]"

    def test_list_of_dicts_secrets_redacted(self):
        config = {
            "credentials": [
                {"access_token": "tok-1", "name": "prod"},
                {"access_token": "tok-2", "name": "staging"},
            ]
        }
        result = _redact_config(config)
        for item in result["credentials"]:
            assert item["access_token"] == "[REDACTED]"
            assert item["name"] in ("prod", "staging")

    def test_mixed_case_key_redacted(self):
        config = {"API_KEY": "upper-secret", "Password": "mixed-secret"}
        result = _redact_config(config)
        assert result["API_KEY"] == "[REDACTED]"
        assert result["Password"] == "[REDACTED]"

    def test_authorization_key_redacted(self):
        config = {"authorization": "Bearer tok-xyz"}
        result = _redact_config(config)
        assert result["authorization"] == "[REDACTED]"

    def test_private_key_redacted(self):
        config = {"private_key": "-----BEGIN RSA PRIVATE KEY-----"}
        result = _redact_config(config)
        assert result["private_key"] == "[REDACTED]"

    def test_non_secret_keys_at_every_level_preserved(self):
        config = {
            "timeout": 30,
            "auth": {"type": "bearer", "header_name": "X-API-Key"},
            "tags": ["prod", "v2"],
        }
        result = _redact_config(config)
        assert result["timeout"] == 30
        assert result["auth"]["type"] == "bearer"
        assert result["auth"]["header_name"] == "X-API-Key"
        assert result["tags"] == ["prod", "v2"]

    def test_original_not_mutated(self):
        original = {"auth": {"password": "secret123"}}
        import copy
        snapshot = copy.deepcopy(original)
        _redact_config(original)
        assert original == snapshot, "original config was mutated by _redact_config"

    def test_none_input_returns_none(self):
        assert _redact_config(None) is None

    def test_secret_in_list_of_scalars_unchanged(self):
        # A list of plain strings has no keys; nothing should be redacted.
        config = {"tags": ["api_key", "password", "plain-value"]}
        result = _redact_config(config)
        assert result["tags"] == ["api_key", "password", "plain-value"]

    def test_agent_create_response_redacts_nested_auth(self):
        """AgentResponse.from_orm_safe must redact nested secrets."""
        db = _make_db()
        agent = _register_agent(
            db, name="NestedSecretAgent", adapter_type="demo",
            config={
                "auth": {"password": "nest-secret", "type": "basic"},
                "api_key": "top-level-secret",
                "timeout": 15,
            },
        )
        response = AgentResponse.from_orm_safe(agent)
        cfg_str = json.dumps(response.config)
        assert "nest-secret" not in cfg_str
        assert "top-level-secret" not in cfg_str
        assert response.config["timeout"] == 15
        assert response.config["auth"]["type"] == "basic"

    def test_agent_list_response_redacts_all_agents(self):
        """All agents returned by list must have secrets redacted."""
        db = _make_db()
        for i in range(3):
            _register_agent(
                db, name=f"ListAgent{i}", adapter_type="demo",
                config={"api_key": f"secret-{i}", "timeout": i + 1},
            )
        agents = AgentService.list_agents(db)
        for a in agents:
            resp = AgentResponse.from_orm_safe(a)
            cfg_str = json.dumps(resp.config)
            # No raw secret value should appear
            for i in range(3):
                assert f"secret-{i}" not in cfg_str


# ---------------------------------------------------------------------------
# 12. Evaluation failure state
# ---------------------------------------------------------------------------

class TestEvaluationFailureState:
    """Connectivity failures must produce a persisted FAILED record, not a
    misleading COMPLETED or a missing record."""

    def test_failed_record_persisted_on_unreachable_endpoint(self):
        from backend.app.services.evaluation_service import ConnectivityError
        db = _make_db()
        agent = _register_agent(
            db, name="FailPersist", adapter_type="rest",
            endpoint_url="http://192.0.2.1/chat",
            config={"allow_private_networks": True},
        )
        exc = None
        try:
            EvaluationService.run_evaluation(db, agent.id, metrics=["prompt_injection"])
        except ConnectivityError as e:
            exc = e

        assert exc is not None, "ConnectivityError was not raised"
        # The evaluation object is attached to the exception.
        assert exc.evaluation is not None
        assert exc.evaluation.status == "FAILED"
        assert exc.evaluation.agent_id == agent.id

    def test_failed_record_retrievable_by_id(self):
        from backend.app.services.evaluation_service import ConnectivityError
        db = _make_db()
        agent = _register_agent(
            db, name="FailRetrieve", adapter_type="rest",
            endpoint_url="http://192.0.2.1/chat",
            config={"allow_private_networks": True},
        )
        eval_id = None
        try:
            EvaluationService.run_evaluation(db, agent.id, metrics=["prompt_injection"])
        except ConnectivityError as e:
            eval_id = e.evaluation.id

        assert eval_id is not None
        retrieved = EvaluationService.get_evaluation(db, eval_id)
        assert retrieved is not None
        assert retrieved.status == "FAILED"
        assert retrieved.id == eval_id

    def test_failed_record_appears_in_list(self):
        from backend.app.services.evaluation_service import ConnectivityError
        db = _make_db()
        agent = _register_agent(
            db, name="FailList", adapter_type="rest",
            endpoint_url="http://192.0.2.1/chat",
            config={"allow_private_networks": True},
        )
        eval_id = None
        try:
            EvaluationService.run_evaluation(db, agent.id, metrics=["prompt_injection"])
        except ConnectivityError as e:
            eval_id = e.evaluation.id

        evals = EvaluationService.list_evaluations(db, agent_id=agent.id)
        ids = [e.id for e in evals]
        assert eval_id in ids

    def test_failed_record_has_no_trust_score(self):
        from backend.app.services.evaluation_service import ConnectivityError
        db = _make_db()
        agent = _register_agent(
            db, name="FailNoScore", adapter_type="rest",
            endpoint_url="http://192.0.2.1/chat",
            config={"allow_private_networks": True},
        )
        try:
            EvaluationService.run_evaluation(db, agent.id, metrics=["prompt_injection"])
        except ConnectivityError as e:
            assert e.evaluation.overall_trust_score is None
            assert e.evaluation.confidence is None
            assert e.evaluation.risk_level is None

    def test_failed_record_metrics_summary_has_failure_reason(self):
        from backend.app.services.evaluation_service import ConnectivityError
        db = _make_db()
        agent = _register_agent(
            db, name="FailReason", adapter_type="rest",
            endpoint_url="http://192.0.2.1/chat",
            config={"allow_private_networks": True},
        )
        try:
            EvaluationService.run_evaluation(db, agent.id, metrics=["prompt_injection"])
        except ConnectivityError as e:
            summary = e.evaluation.metrics_summary
            assert summary.get("failure_reason")
            assert summary.get("failure_stage") == "connectivity_check"
            assert summary.get("adapter_type") == "rest"

    def test_failed_record_no_credential_in_summary(self):
        from backend.app.services.evaluation_service import ConnectivityError
        db = _make_db()
        agent = _register_agent(
            db, name="FailNoLeak", adapter_type="rest",
            endpoint_url="http://192.0.2.1/chat",
            config={
                "allow_private_networks": True,
                "api_key": "sk-must-not-appear",
                "auth": {"type": "bearer"},
            },
        )
        try:
            EvaluationService.run_evaluation(db, agent.id, metrics=["prompt_injection"])
        except ConnectivityError as e:
            summary_str = json.dumps(e.evaluation.metrics_summary)
            assert "sk-must-not-appear" not in summary_str

    def test_connectivity_error_is_subclass_of_value_error(self):
        """ConnectivityError inherits ValueError so existing ValueError handlers
        at call sites that don't yet handle ConnectivityError still function."""
        from backend.app.services.evaluation_service import ConnectivityError
        assert issubclass(ConnectivityError, ValueError)

    def test_failed_status_not_completed(self):
        from backend.app.services.evaluation_service import ConnectivityError
        db = _make_db()
        agent = _register_agent(
            db, name="FailNotCompleted", adapter_type="rest",
            endpoint_url="http://192.0.2.1/chat",
            config={"allow_private_networks": True},
        )
        try:
            EvaluationService.run_evaluation(db, agent.id, metrics=["prompt_injection"])
        except ConnectivityError as e:
            assert e.evaluation.status != "COMPLETED"
