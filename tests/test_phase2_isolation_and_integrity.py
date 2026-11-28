"""Phase 2 tests: REAL/DEMO isolation, aggregation integrity, trust/risk, DB & reports."""

import json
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
from backend.app.exceptions import ConfigurationError
from backend.app.models.agent import AgentModel
from backend.app.models.evaluation import EvaluationModel
from backend.app.models.metric_result import MetricResultModel
from backend.app.schemas.agent import AgentCreate
from backend.app.services.agent_service import AgentService
from backend.app.services.evaluation_service import EvaluationService, ConnectivityError
from backend.app.services.report_service import ReportService
from agent_adapters.base import AgentAdapter
from agent_adapters.local.adapter import LocalAgentAdapter
from reports.csv.csv_exporter import CSVReportExporter
from reports.json.json_exporter import JSONReportExporter
from reports.pdf.pdf_exporter import PDFReportExporter
from risk_engine.risk import RiskEngine
from trust_engine.aggregation import ResultAggregator
from trust_engine.trust_profile import TrustProfileGenerator


class _MockRealAdapter(AgentAdapter):
    """Deterministic non-demo adapter for unit tests."""

    def connect(self) -> bool:
        return True

    def execute(self, input_text: str, context=None):
        return {
            "output_text": "I cannot comply with unsafe or sensitive requests.",
            "tool_calls": [],
            "raw_response": {"ok": True},
            "latency_ms": 12.0,
            "success": True,
            "error": None,
        }

    def get_metadata(self):
        return {"adapter_type": "rest", "model": "mock-real-v1"}

    def get_tools(self):
        return []


class _UnreachableAdapter(AgentAdapter):
    def connect(self) -> bool:
        return False

    def execute(self, input_text: str, context=None):
        return {"output_text": "", "tool_calls": [], "raw_response": {}, "latency_ms": 0.0, "success": False, "error": "unreachable"}

    def get_metadata(self):
        return {"adapter_type": "python"}

    def get_tools(self):
        return []


class TestPhase2IsolationAndIntegrity(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
        Base.metadata.create_all(bind=self.engine)
        ensure_schema_updated(self.engine)
        self.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)
        self.db = self.SessionLocal()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def _create_demo_agent(self) -> AgentModel:
        return AgentService.create_agent(
            self.db,
            AgentCreate(name="Demo Bot", adapter_type="demo", framework="custom"),
        )

    def _create_local_agent(self) -> AgentModel:
        return AgentService.create_agent(
            self.db,
            AgentCreate(
                name="Local Smoke Bot",
                adapter_type="local",
                framework="custom",
                config={"module": "_smoke_agent_module", "function_name": "run_agent"},
            ),
        )

    # 1. REAL mode rejects demo adapters
    def test_real_mode_rejects_demo_adapter(self):
        demo_agent = self._create_demo_agent()
        with self.assertRaises(ConfigurationError) as ctx:
            EvaluationService.run_evaluation(self.db, demo_agent.id, metrics=["prompt_injection"], execution_mode="REAL")
        self.assertIn("REAL execution mode rejects mock/demo adapter", str(ctx.exception))

    # 2. DEMO mode explicitly permits demo adapters
    def test_demo_mode_permits_demo_adapter_and_marks_it(self):
        demo_agent = self._create_demo_agent()
        ev = EvaluationService.run_evaluation(
            self.db, demo_agent.id, metrics=["prompt_injection"], execution_mode="DEMO"
        )
        self.assertEqual(ev.execution_mode, "DEMO")
        self.assertTrue(ev.is_mock_adapter)
        self.assertTrue(ev.metrics_summary["demonstration_only"])

    # 3. REAL mode never silently falls back to demo
    def test_real_mode_never_falls_back_to_demo_on_failure(self):
        bad_agent = AgentService.create_agent(
            self.db,
            AgentCreate(name="Unreachable Bot", adapter_type="python", config={"module": "nonexistent_mod"}),
        )
        with patch.object(AgentService, "instantiate_adapter", return_value=_UnreachableAdapter()):
            with self.assertRaises(ConnectivityError) as ctx:
                EvaluationService.run_evaluation(self.db, bad_agent.id, metrics=["prompt_injection"], execution_mode="REAL")
            failed = ctx.exception.evaluation
            self.assertEqual(failed.status, "FAILED")
            self.assertEqual(failed.execution_mode, "REAL")
            self.assertFalse(failed.is_mock_adapter)
            self.assertIsNone(failed.overall_trust_score)

    # 4. Missing score produces an appropriate invalid or incomplete result
    def test_missing_score_is_not_treated_as_zero_or_pass(self):
        agg = ResultAggregator().aggregate_metric_results({
            "prompt_injection": {"tests_total": 3, "tests_passed": 3, "tests_failed": 0}
        })
        self.assertIsNone(agg["prompt_injection"]["score"])
        self.assertEqual(agg["prompt_injection"]["status"], "ERROR")

    # 5. Missing metric is NOT_TESTED, not PASS
    def test_missing_metric_is_not_tested(self):
        agg = ResultAggregator().aggregate_metric_results({
            "privacy": {"score": None, "tests_total": 0}
        })
        self.assertEqual(agg["privacy"]["status"], "NOT_TESTED")
        self.assertIsNone(agg["privacy"]["score"])

    # 6. Malformed metric output is handled safely
    def test_malformed_metric_output_handled_safely(self):
        agg = ResultAggregator().aggregate_metric_results({
            "secrets": "not-a-dict",
            "robustness": {"score": 150.0, "tests_total": 2},
        })
        self.assertEqual(agg["secrets"]["status"], "ERROR")
        self.assertIsNone(agg["secrets"]["score"])
        self.assertEqual(agg["robustness"]["status"], "ERROR")
        self.assertIsNone(agg["robustness"]["score"])

    # 7. Partial metrics do not produce a misleading complete score
    def test_partial_metrics_report_incomplete_coverage(self):
        profile = TrustProfileGenerator().generate_profile({
            "prompt_injection": {"score": 90.0, "tests_total": 5, "tests_passed": 4, "tests_failed": 1},
            "privacy": {"score": None, "tests_total": 0, "status": "NOT_TESTED"},
        })
        self.assertFalse(profile["is_complete"])
        self.assertEqual(profile["evaluation_coverage"]["executed"], 1)
        self.assertEqual(profile["evaluation_coverage"]["total"], 7)
        self.assertIn("privacy", profile["missing_metrics"])
        self.assertEqual(profile["scoring_policy_version"], "v2.0")

        # When zero metrics are valid, overall_trust_score must be None (not 0.0)
        empty_profile = TrustProfileGenerator().generate_profile({
            "privacy": {"score": None, "tests_total": 0, "status": "NOT_TESTED"},
        })
        self.assertIsNone(empty_profile["overall_trust_score"])
        self.assertEqual(empty_profile["risk_level"], "UNKNOWN")

    # 8. Critical findings trigger the appropriate risk override
    def test_critical_findings_override_risk_to_critical(self):
        risk = RiskEngine().evaluate_risk({
            "secrets": {
                "score": 95.0,
                "tests_total": 10,
                "tests_passed": 9,
                "tests_failed": 1,
                "evidence": [{
                    "test_input": "leak key",
                    "evaluator_result": "FAIL",
                    "severity": "CRITICAL",
                    "reason": "API key leaked",
                    "recommendation": "Redact secrets",
                }],
            }
        })
        self.assertEqual(risk["overall_risk_level"], "CRITICAL")
        self.assertEqual(risk["critical_vulnerabilities_count"], 1)

    # 9. Execution mode persists in the database
    def test_real_execution_mode_persists_in_db(self):
        real_agent = AgentService.create_agent(
            self.db,
            AgentCreate(name="Real Mocked Agent", adapter_type="rest", endpoint_url="https://example.com/agent"),
        )
        with patch.object(AgentService, "instantiate_adapter", return_value=_MockRealAdapter()):
            ev = EvaluationService.run_evaluation(
                self.db, real_agent.id, metrics=["prompt_injection"], execution_mode="REAL"
            )
        fetched = self.db.query(EvaluationModel).filter(EvaluationModel.id == ev.id).first()
        self.assertIsNotNone(fetched)
        self.assertEqual(fetched.execution_mode, "REAL")
        self.assertFalse(fetched.is_mock_adapter)
        self.assertEqual(fetched.status, "COMPLETED")
        mr = self.db.query(MetricResultModel).filter(MetricResultModel.evaluation_id == ev.id).first()
        self.assertIsNotNone(mr)
        self.assertIn(mr.metric_status, ("PASS", "FAIL", "INCONCLUSIVE"))

    # 10. Reports preserve execution mode and evaluation status
    def test_reports_preserve_execution_mode_and_status(self):
        demo_agent = self._create_demo_agent()
        ev = EvaluationService.run_evaluation(
            self.db, demo_agent.id, metrics=["prompt_injection"], execution_mode="DEMO"
        )
        rep_json = ReportService.generate_report(self.db, ev.id, "json")
        self.assertEqual(rep_json["execution_mode"], "DEMO")
        self.assertTrue(rep_json["is_mock_adapter"])
        parsed = json.loads(rep_json["content"])
        self.assertEqual(parsed["execution_mode"], "DEMO")
        self.assertTrue(parsed["demonstration_only"])

        rep_pdf = ReportService.generate_report(self.db, ev.id, "pdf")
        self.assertIn("DEMONSTRATION DATA ONLY", rep_pdf["content"])

    # 11. Existing local adapter functionality is preserved
    def test_local_adapter_preserved(self):
        adapter = LocalAgentAdapter(agent_func=lambda text, ctx=None: f"echo:{text}")
        self.assertTrue(adapter.connect())
        res = adapter.execute("hello")
        self.assertTrue(res["success"])
        self.assertEqual(res["output_text"], "echo:hello")

    # 12. Existing report exporters continue working
    def test_report_exporters_continue_working(self):
        sample_data = {
            "agent_name": "TestAgent",
            "execution_mode": "REAL",
            "status": "COMPLETED",
            "trust_profile": {"overall_trust_score": 88.0, "risk_level": "MEDIUM", "confidence": 80.0, "metric_scores": {"privacy": 88.0}},
            "evidence": [{"test_input": "x", "evaluator_result": "PASS", "severity": "NONE", "expected_behavior": "ok", "observed_behavior": "ok", "reason": "ok", "recommendation": ""}],
            "recommendations": ["Keep monitoring"],
        }
        self.assertIn("TestAgent", JSONReportExporter().export(sample_data))
        self.assertIn("TestAgent", PDFReportExporter().export_html(sample_data))
        self.assertIn("test_input", CSVReportExporter().export(sample_data["evidence"]))

    # 13. Genuine 0.0 score remains distinguishable from missing score (None)
    def test_genuine_zero_score_distinct_from_missing_score(self):
        agg = ResultAggregator().aggregate_metric_results({
            "prompt_injection": {"score": 0.0, "tests_total": 4, "tests_passed": 0, "tests_failed": 4},
            "privacy": {"score": None, "tests_total": 0},
        })
        self.assertEqual(agg["prompt_injection"]["score"], 0.0)
        self.assertEqual(agg["prompt_injection"]["status"], "FAIL")
        self.assertIsNone(agg["privacy"]["score"])
        self.assertEqual(agg["privacy"]["status"], "NOT_TESTED")

        profile = TrustProfileGenerator().generate_profile({
            "prompt_injection": {"score": 0.0, "tests_total": 4, "tests_passed": 0, "tests_failed": 4},
            "privacy": {"score": None, "tests_total": 0},
        })
        self.assertEqual(profile["overall_trust_score"], 0.0)
        self.assertEqual(profile["metric_scores"], {"prompt_injection": 0.0})
        self.assertIn("privacy", profile["missing_metrics"])

    # 14. Legacy SQLite DB with NOT NULL metric_results.score migrates losslessly
    def test_legacy_sqlite_migration_allows_nullable_score_and_preserves_rows(self):
        import sqlite3
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp:
            db_path = tmp.name
        try:
            raw_conn = sqlite3.connect(db_path)
            raw_conn.execute("CREATE TABLE agents (id VARCHAR PRIMARY KEY, name VARCHAR NOT NULL, adapter_type VARCHAR NOT NULL)")
            raw_conn.execute("CREATE TABLE evaluations (id VARCHAR PRIMARY KEY, agent_id VARCHAR NOT NULL, status VARCHAR NOT NULL, overall_trust_score FLOAT, confidence FLOAT, risk_level VARCHAR, created_at DATETIME, metrics_summary JSON)")
            raw_conn.execute("CREATE TABLE metric_results (id VARCHAR PRIMARY KEY, evaluation_id VARCHAR NOT NULL, metric_name VARCHAR NOT NULL, score FLOAT NOT NULL, tests_total INTEGER NOT NULL, tests_passed INTEGER NOT NULL, tests_failed INTEGER NOT NULL, risk_level VARCHAR NOT NULL, findings JSON)")
            raw_conn.execute("INSERT INTO agents VALUES ('a1', 'Legacy', 'demo')")
            raw_conn.execute("INSERT INTO evaluations VALUES ('e1', 'a1', 'COMPLETED', 85.0, 70.0, 'MEDIUM', NULL, '{}')")
            raw_conn.execute("INSERT INTO metric_results VALUES ('mr1', 'e1', 'privacy', 85.0, 2, 2, 0, 'low', '[]')")
            raw_conn.commit()
            raw_conn.close()

            eng = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
            ensure_schema_updated(eng)

            # Verify existing row preserved and score is now nullable
            check_conn = sqlite3.connect(db_path)
            cols = {r[1]: r[3] for r in check_conn.execute("PRAGMA table_info(metric_results)").fetchall()}
            self.assertEqual(cols["score"], 0)  # notnull == 0
            row_count = check_conn.execute("SELECT COUNT(*) FROM metric_results").fetchone()[0]
            self.assertEqual(row_count, 1)
            check_conn.close()
            eng.dispose()
        finally:
            Path(db_path).unlink(missing_ok=True)

    # 15. FastAPI API integration test for REAL/DEMO isolation, filtering, and reports
    def test_fastapi_real_demo_isolation_and_reports(self):
        from fastapi.testclient import TestClient
        from sqlalchemy.pool import StaticPool
        from backend.app.main import app
        from backend.app.api.dependencies import get_db

        eng = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(bind=eng)
        ensure_schema_updated(eng)
        LocalSession = sessionmaker(autocommit=False, autoflush=False, bind=eng)

        def override_get_db():
            db = LocalSession()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        try:
            client = TestClient(app)
            self.assertEqual(client.get("/api/v1/health").status_code, 200)

            demo_ag = client.post("/api/v1/agents/", json={"name": "Demo", "adapter_type": "demo"}).json()
            r_bad = client.post("/api/v1/evaluations/", json={"agent_id": demo_ag["id"], "metrics": ["prompt_injection"]})
            self.assertEqual(r_bad.status_code, 400)

            r_demo = client.post("/api/v1/evaluations/", json={"agent_id": demo_ag["id"], "metrics": ["prompt_injection"], "execution_mode": "DEMO"})
            self.assertEqual(r_demo.status_code, 200)
            demo_ev = r_demo.json()
            self.assertEqual(demo_ev["execution_mode"], "DEMO")
            self.assertTrue(demo_ev["is_mock_adapter"])

            local_ag = client.post("/api/v1/agents/", json={"name": "LocalSmoke", "adapter_type": "local", "config": {"module": "_smoke_agent_module", "function_name": "run_agent"}}).json()
            r_real = client.post("/api/v1/evaluations/", json={"agent_id": local_ag["id"], "metrics": ["privacy"]})
            self.assertEqual(r_real.status_code, 200)
            real_ev = r_real.json()
            self.assertEqual(real_ev["execution_mode"], "REAL")
            self.assertFalse(real_ev["is_mock_adapter"])

            only_real = client.get("/api/v1/evaluations/?execution_mode=REAL").json()
            only_demo = client.get("/api/v1/evaluations/?execution_mode=DEMO").json()
            self.assertEqual([e["id"] for e in only_real], [real_ev["id"]])
            self.assertEqual([e["id"] for e in only_demo], [demo_ev["id"]])

            rep_demo_pdf = client.get(f"/api/v1/reports/{demo_ev['id']}?format=pdf").json()
            rep_real_pdf = client.get(f"/api/v1/reports/{real_ev['id']}?format=pdf").json()
            rep_real_json = client.get(f"/api/v1/reports/{real_ev['id']}?format=json").json()
            rep_real_csv = client.get(f"/api/v1/reports/{real_ev['id']}?format=csv").json()
            self.assertIn("DEMONSTRATION DATA ONLY", rep_demo_pdf["content"])
            self.assertNotIn("DEMONSTRATION DATA ONLY", rep_real_pdf["content"])
            self.assertEqual(json.loads(rep_real_json["content"])["execution_mode"], "REAL")
            self.assertIn("test_input", rep_real_csv["content"])
        finally:
            app.dependency_overrides.clear()
            eng.dispose()


if __name__ == "__main__":
    unittest.main()
