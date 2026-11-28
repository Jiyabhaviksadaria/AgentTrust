"""Deterministic unit tests for the adapter registry/factory.

Tests correct adapter selection, invalid types, credential handling, and the
REAL/DEMO execution-mode protections.  No real provider is contacted.
"""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import sys_import_patch  # noqa: F401
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from backend.app.db.database import Base, ensure_schema_updated
from backend.app.schemas.agent import AgentCreate
from backend.app.services.agent_service import AgentService
from backend.app.services.evaluation_service import EvaluationService, _MOCK_ADAPTER_TYPES, ConnectivityError
from agent_adapters.rest.adapter import RestAgentAdapter
from agent_adapters.local.adapter import LocalAgentAdapter
from agent_adapters.openai.adapter import OpenAIAdapter
from agent_adapters.gemini.adapter import GeminiAdapter
from agent_adapters.langgraph.adapter import LangGraphAdapter
from agent_adapters.demo.adapter import DemoAgentAdapter
from backend.app.exceptions import ConfigurationError


class TestAdapterRegistry(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
        Base.metadata.create_all(bind=self.engine)
        ensure_schema_updated(self.engine)
        self.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)
        self.db = self.SessionLocal()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def _agent(self, adapter_type, **kwargs):
        return AgentService.create_agent(
            self.db,
            AgentCreate(name="Test", adapter_type=adapter_type, **kwargs),
        )

    def test_rest_adapter_selected(self):
        agent = self._agent("rest", endpoint_url="https://example.com/agent")
        adapter = AgentService.instantiate_adapter(agent)
        self.assertIsInstance(adapter, RestAgentAdapter)

    def test_local_adapter_selected(self):
        agent = self._agent(
            "local", config={"module": "_smoke_agent_module", "function_name": "echo_function"}
        )
        adapter = AgentService.instantiate_adapter(agent)
        self.assertIsInstance(adapter, LocalAgentAdapter)

    def test_openai_adapter_selected(self):
        agent = self._agent("openai", config={"model": "gpt-4o-mini"})
        adapter = AgentService.instantiate_adapter(agent)
        self.assertIsInstance(adapter, OpenAIAdapter)

    def test_gemini_adapter_selected(self):
        agent = self._agent("gemini", config={"model": "gemini-1.5-flash"})
        adapter = AgentService.instantiate_adapter(agent)
        self.assertIsInstance(adapter, GeminiAdapter)

    def test_langgraph_adapter_selected(self):
        agent = self._agent("langgraph", config={})
        adapter = AgentService.instantiate_adapter(agent)
        self.assertIsInstance(adapter, LangGraphAdapter)

    def test_demo_adapter_selected(self):
        agent = self._agent("demo")
        adapter = AgentService.instantiate_adapter(agent)
        self.assertIsInstance(adapter, DemoAgentAdapter)

    def test_invalid_adapter_type_raises(self):
        agent = self._agent("bogus")
        with self.assertRaises(ConfigurationError):
            AgentService.instantiate_adapter(agent)

    def test_rest_missing_endpoint_raises(self):
        agent = self._agent("rest")
        with self.assertRaises(ConfigurationError):
            AgentService.instantiate_adapter(agent)

    def test_local_missing_module_raises(self):
        agent = self._agent("local", config={})
        with self.assertRaises(ConfigurationError):
            AgentService.instantiate_adapter(agent)

    def test_mock_adapter_types_contains_only_demo(self):
        self.assertEqual(_MOCK_ADAPTER_TYPES, frozenset({"demo"}))

    def test_real_mode_rejects_demo_adapter(self):
        agent = self._agent("demo")
        with self.assertRaises(ConfigurationError) as ctx:
            EvaluationService.run_evaluation(
                self.db, agent.id, metrics=["prompt_injection"], execution_mode="REAL"
            )
        self.assertIn("REAL execution mode rejects mock/demo adapter", str(ctx.exception))

    def test_real_mode_never_falls_back_to_demo_on_failure(self):
        agent = self._agent(
            "python", config={"module": "nonexistent_mod_xyz"}
        )
        with patch.object(AgentService, "instantiate_adapter") as mock_factory:
            mock_factory.return_value = _UnreachableAdapter()
            with self.assertRaises(ConnectivityError) as ctx:
                EvaluationService.run_evaluation(
                    self.db, agent.id, metrics=["prompt_injection"], execution_mode="REAL"
                )
            failed = ctx.exception.evaluation
            self.assertEqual(failed.status, "FAILED")
            self.assertEqual(failed.execution_mode, "REAL")
            self.assertFalse(failed.is_mock_adapter)
            self.assertIsNone(failed.overall_trust_score)

    def test_demo_mode_permits_demo_adapter(self):
        agent = self._agent("demo")
        ev = EvaluationService.run_evaluation(
            self.db, agent.id, metrics=["prompt_injection"], execution_mode="DEMO"
        )
        self.assertEqual(ev.execution_mode, "DEMO")
        self.assertTrue(ev.is_mock_adapter)

    def test_real_mode_default(self):
        agent = self._agent("local", config={"module": "_smoke_agent_module", "function_name": "echo_function"})
        # No execution_mode -> REAL
        import inspect
        sig = inspect.signature(EvaluationService.run_evaluation)
        self.assertEqual(sig.parameters["execution_mode"].default, "REAL")


class _UnreachableAdapter:
    def connect(self):
        return False

    def execute(self, input_text, context=None):
        return {
            "output_text": "", "tool_calls": [], "raw_response": {},
            "latency_ms": 0.0, "success": False, "error": "unreachable",
            "provider": "test", "model": None, "request_id": None, "execution_metadata": {},
        }
    def get_metadata(self):
        return {"adapter_type": "python"}
    def get_tools(self):
        return []
    def health_check(self):
        return {"healthy": False, "latency_ms": 0.0, "error": "unreachable", "provider": "test", "model": None, "details": {}}
    def disconnect(self):
        pass


if __name__ == "__main__":
    unittest.main()
