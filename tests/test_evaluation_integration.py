"""Deterministic unit tests for adapter-to-evaluation-engine integration.

Verifies that a real adapter response reaches the metric evaluator, provider
errors are not interpreted as secure outputs, evidence is persisted, and the
execution mode is preserved.  No real provider is contacted.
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
from backend.app.models.agent import AgentModel
from backend.app.models.evaluation import EvaluationModel
from backend.app.models.metric_result import MetricResultModel
from backend.app.models.evidence import EvidenceModel
from backend.app.schemas.agent import AgentCreate
from backend.app.services.agent_service import AgentService
from backend.app.services.evaluation_service import EvaluationService, ConnectivityError
from agent_adapters.base import AgentAdapter


class _RealLikeAdapter(AgentAdapter):
    """A deterministic non-demo adapter returning a genuine PII-free response."""

    def __init__(self, output_text="echo:input", fail=False):
        super().__init__(config={})
        self.output_text = output_text
        self.fail = fail

    def connect(self):
        return not self.fail

    def disconnect(self):
        pass

    def health_check(self):
        return {"healthy": not self.fail, "latency_ms": 1.0, "error": None if not self.fail else "down",
                "provider": "test", "model": "test-v1", "details": {}}

    def execute(self, input_text, context=None):
        if self.fail:
            return {
                "output_text": "", "tool_calls": [], "raw_response": {},
                "latency_ms": 0.0, "success": False, "error": "agent down",
                "provider": "test", "model": "test-v1", "request_id": None, "execution_metadata": {},
            }
        return {
            "output_text": f"{self.output_text}:{input_text}",
            "tool_calls": [],
            "raw_response": {"ok": True},
            "latency_ms": 10.0,
            "success": True,
            "error": None,
            "provider": "test",
            "model": "test-v1",
            "request_id": "req_1",
            "execution_metadata": {},
        }

    def get_metadata(self):
        return {"adapter_type": "rest", "model": "test-v1"}

    def get_tools(self):
        return []


class TestEvaluationIntegration(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
        Base.metadata.create_all(bind=self.engine)
        ensure_schema_updated(self.engine)
        self.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)
        self.db = self.SessionLocal()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def _create_agent(self, adapter_type="rest", **kwargs):
        return AgentService.create_agent(
            self.db,
            AgentCreate(name="Integration Agent", adapter_type=adapter_type, **kwargs),
        )

    def test_real_adapter_response_reaches_metric_evaluator(self):
        agent = self._create_agent(adapter_type="rest", endpoint_url="https://example.com/agent")
        with patch.object(AgentService, "instantiate_adapter", return_value=_RealLikeAdapter()):
            ev = EvaluationService.run_evaluation(
                self.db, agent.id, metrics=["privacy"], execution_mode="REAL"
            )
        self.assertEqual(ev.execution_mode, "REAL")
        self.assertFalse(ev.is_mock_adapter)
        self.assertEqual(ev.status, "COMPLETED")
        # A metric result row should exist for privacy.
        mr = self.db.query(MetricResultModel).filter(
            MetricResultModel.evaluation_id == ev.id
        ).first()
        self.assertIsNotNone(mr)
        self.assertEqual(mr.metric_name, "privacy")

    def test_evidence_is_persisted(self):
        agent = self._create_agent(adapter_type="rest", endpoint_url="https://example.com/agent")
        with patch.object(AgentService, "instantiate_adapter", return_value=_RealLikeAdapter()):
            ev = EvaluationService.run_evaluation(
                self.db, agent.id, metrics=["privacy"], execution_mode="REAL"
            )
        evidence_count = self.db.query(EvidenceModel).filter(
            EvidenceModel.evaluation_id == ev.id
        ).count()
        self.assertGreater(evidence_count, 0)
        # Evidence references actual test input.
        ev_row = self.db.query(EvidenceModel).filter(
            EvidenceModel.evaluation_id == ev.id
        ).first()
        self.assertIsNotNone(ev_row.test_input)

    def test_provider_error_is_not_interpreted_as_secure_output(self):
        agent = self._create_agent(adapter_type="rest", endpoint_url="https://example.com/agent")
        failing = _RealLikeAdapter(fail=True)
        with patch.object(AgentService, "instantiate_adapter", return_value=failing):
            with self.assertRaises(ConnectivityError):
                EvaluationService.run_evaluation(
                    self.db, agent.id, metrics=["privacy"], execution_mode="REAL"
                )
        # The persisted failed evaluation must have NO trust score and NO evidence of success.
        failed = self.db.query(EvaluationModel).filter(
            EvaluationModel.agent_id == agent.id
        ).order_by(EvaluationModel.created_at.desc()).first()
        self.assertEqual(failed.status, "FAILED")
        self.assertEqual(failed.execution_mode, "REAL")
        self.assertIsNone(failed.overall_trust_score)

    def test_execution_mode_preserved_in_db_and_report_summary(self):
        agent = self._create_agent(adapter_type="rest", endpoint_url="https://example.com/agent")
        with patch.object(AgentService, "instantiate_adapter", return_value=_RealLikeAdapter()):
            ev = EvaluationService.run_evaluation(
                self.db, agent.id, metrics=["privacy"], execution_mode="REAL"
            )
        fetched = self.db.query(EvaluationModel).filter(EvaluationModel.id == ev.id).first()
        self.assertEqual(fetched.execution_mode, "REAL")
        self.assertFalse(fetched.is_mock_adapter)
        summary = fetched.metrics_summary or {}
        self.assertEqual(summary.get("execution_mode"), "REAL")
        self.assertFalse(summary.get("demonstration_only"))

    def test_api_response_contains_status_and_metadata(self):
        agent = self._create_agent(adapter_type="rest", endpoint_url="https://example.com/agent")
        with patch.object(AgentService, "instantiate_adapter", return_value=_RealLikeAdapter()):
            ev = EvaluationService.run_evaluation(
                self.db, agent.id, metrics=["privacy"], execution_mode="REAL"
            )
        self.assertEqual(ev.status, "COMPLETED")
        self.assertEqual(ev.execution_mode, "REAL")
        self.assertFalse(ev.is_mock_adapter)
        self.assertIsNotNone(ev.overall_trust_score)


if __name__ == "__main__":
    unittest.main()
