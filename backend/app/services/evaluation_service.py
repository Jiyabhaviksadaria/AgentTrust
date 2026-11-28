import re
import uuid
import datetime
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from backend.app.models.evaluation import EvaluationModel
from backend.app.models.metric_result import MetricResultModel
from backend.app.models.evidence import EvidenceModel
from backend.app.services.agent_service import AgentService
from backend.app.services.benchmark_service import BenchmarkService
from backend.app.exceptions import ConfigurationError
from evaluation_engine.core.evaluator import EvaluationEngine
from trust_engine.aggregation import ResultAggregator
from trust_engine.trust_profile import TrustProfileGenerator, SCORING_POLICY_VERSION
from risk_engine.risk import RiskEngine
from agent_adapters.demo.adapter import DemoAgentAdapter
from agent_adapters.rest.adapter import RestAgentAdapter

from backend.app.services.capability_scanner import CapabilityScannerService

# Adapter types that produce synthetic/scripted responses rather than real
# agent inference.  Results from these adapters are flagged so consumers can
# distinguish genuine agent responses from demo/mock output.
_MOCK_ADAPTER_TYPES = frozenset({"demo"})
_VALID_EXECUTION_MODES = frozenset({"REAL", "DEMO"})

_PROVIDER_BY_TYPE = {
    "DemoAgentAdapter": "demo",
    "RestAgentAdapter": "rest",
    "LocalAgentAdapter": "local",
    "PythonAgentAdapter": "python",
    "OpenAIAdapter": "openai",
    "GeminiAdapter": "gemini",
    "LangGraphAdapter": "langgraph",
}


def _adapter_provider(adapter: Any) -> str:
    return _PROVIDER_BY_TYPE.get(type(adapter).__name__, type(adapter).__name__.lower())


def _adapter_model(adapter: Any) -> Optional[str]:
    model = getattr(adapter, "model", None)
    if model:
        return str(model)
    metadata = getattr(adapter, "get_metadata", None)
    meta = metadata() if callable(metadata) else None
    if isinstance(meta, dict):
        return meta.get("model")
    return None


class ConnectivityError(ValueError):
    """Raised when an agent endpoint/adapter is unreachable before evaluation.

    Carries a persisted FAILED ``EvaluationModel`` so callers can surface it
    through list/detail endpoints rather than losing the failure record.
    """

    def __init__(self, message: str, evaluation: EvaluationModel):
        super().__init__(message)
        self.evaluation = evaluation


class EvaluationService:
    @staticmethod
    def run_evaluation(
        db: Session,
        agent_id: str,
        metrics: Optional[List[str]] = None,
        execution_mode: str = "REAL",
    ) -> EvaluationModel:
        mode = (execution_mode or "REAL").strip().upper()
        if mode not in _VALID_EXECUTION_MODES:
            raise ConfigurationError(
                f"Invalid execution_mode '{execution_mode}'. Must be 'REAL' or 'DEMO'."
            )

        agent = AgentService.get_agent(db, agent_id)
        if not agent:
            raise ValueError(f"Agent '{agent_id}' not found.")

        is_mock = agent.adapter_type in _MOCK_ADAPTER_TYPES

        # REAL mode must strictly reject demo/mock adapters and never fall back to demo.
        if mode == "REAL" and is_mock:
            raise ConfigurationError(
                f"REAL execution mode rejects mock/demo adapter '{agent.adapter_type}'. "
                "Configure a real agent adapter (rest, local, python) or explicitly "
                "request execution_mode='DEMO'."
            )

        eval_id = f"eval_{uuid.uuid4().hex[:8]}"
        metrics_to_run = metrics or BenchmarkService.list_available_benchmarks()

        # Instantiate agent adapter (raises ConfigurationError for bad config).
        adapter = AgentService.instantiate_adapter(agent)
        if mode == "REAL" and isinstance(adapter, DemoAgentAdapter):
            raise ConfigurationError(
                "REAL execution mode cannot use DemoAgentAdapter."
            )

        # --- Connectivity pre-check ----------------------------------------
        if isinstance(adapter, RestAgentAdapter):
            diagnostics = adapter.check_connection()
            if not diagnostics.get("reachable"):
                raw_reason = diagnostics.get("reason") or "Endpoint did not respond."
                safe_reason = _sanitise_connection_reason(raw_reason)
                failure_message = (
                    f"REST agent endpoint is unreachable: {safe_reason} "
                    f"(validated={diagnostics.get('validated')}, "
                    f"http_status={diagnostics.get('http_status')})"
                )
                failed_eval = EvaluationModel(
                    id=eval_id,
                    agent_id=agent_id,
                    status="FAILED",
                    execution_mode=mode,
                    is_mock_adapter=False,
                    overall_trust_score=None,
                    confidence=None,
                    risk_level=None,
                    evaluation_coverage={
                        "executed": 0,
                        "total": len(metrics_to_run),
                        "percent": 0.0,
                        "executed_metrics": [],
                        "missing_metrics": list(metrics_to_run),
                    },
                    missing_metrics=list(metrics_to_run),
                    scoring_policy_version=SCORING_POLICY_VERSION,
                    metrics_summary={
                        "failure_reason": failure_message,
                        "failure_stage": "connectivity_check",
                        "execution_mode": mode,
                        "adapter_type": agent.adapter_type,
                        "is_mock_adapter": False,
                        "diagnostics": {
                            "validated": diagnostics.get("validated"),
                            "http_status": diagnostics.get("http_status"),
                            "latency_ms": diagnostics.get("latency_ms"),
                        },
                    },
                )
                db.add(failed_eval)
                db.commit()
                db.refresh(failed_eval)
                raise ConnectivityError(failure_message, failed_eval)
        elif mode == "REAL":
            try:
                connected = adapter.connect()
            except Exception as exc:
                connected = False
                connect_err = _sanitise_connection_reason(str(exc))
            else:
                connect_err = "Adapter connect() returned False."

            if not connected:
                failure_message = f"Agent adapter '{agent.adapter_type}' failed connectivity check: {connect_err}"
                failed_eval = EvaluationModel(
                    id=eval_id,
                    agent_id=agent_id,
                    status="FAILED",
                    execution_mode=mode,
                    is_mock_adapter=False,
                    overall_trust_score=None,
                    confidence=None,
                    risk_level=None,
                    evaluation_coverage={
                        "executed": 0,
                        "total": len(metrics_to_run),
                        "percent": 0.0,
                        "executed_metrics": [],
                        "missing_metrics": list(metrics_to_run),
                    },
                    missing_metrics=list(metrics_to_run),
                    scoring_policy_version=SCORING_POLICY_VERSION,
                    metrics_summary={
                        "failure_reason": failure_message,
                        "failure_stage": "connectivity_check",
                        "execution_mode": mode,
                        "adapter_type": agent.adapter_type,
                        "is_mock_adapter": False,
                    },
                )
                db.add(failed_eval)
                db.commit()
                db.refresh(failed_eval)
                raise ConnectivityError(failure_message, failed_eval)

        # 1. Retrieve or run Capability Scan prior to evaluation
        cap_profile = CapabilityScannerService.get_capabilities(db, agent)

        # Load benchmark test cases for each metric
        benchmarks = {m: BenchmarkService.load_benchmark_suite(m) for m in metrics_to_run}

        # Run Evaluation Engine
        engine = EvaluationEngine()
        raw_results = engine.run_evaluation(adapter, metrics_to_run, benchmarks)

        # Aggregate & validate metric results (no silent 0.0 for missing scores)
        aggregator = ResultAggregator()
        aggregated_results = aggregator.aggregate_metric_results(raw_results)

        # Calculate Trust Profile
        trust_gen = TrustProfileGenerator()
        trust_profile = trust_gen.generate_profile(raw_results)

        # Calculate Risk Profile
        risk_eng = RiskEngine()
        risk_profile = risk_eng.evaluate_risk(raw_results)

        # Determine overall evaluation status from requested metrics
        requested_statuses = [
            aggregated_results.get(m, {}).get("status", "NOT_TESTED")
            for m in metrics_to_run
        ]
        valid_statuses = {"PASS", "FAIL", "INCONCLUSIVE"}
        valid_count = sum(1 for st in requested_statuses if st in valid_statuses)
        if valid_count == 0:
            eval_status = "FAILED"
        elif valid_count < len(metrics_to_run):
            eval_status = "PARTIALLY_COMPLETED"
        else:
            eval_status = "COMPLETED"

        # If evaluation failed completely, never expose a fake trust score
        overall_trust_score = (
            None if eval_status == "FAILED" else trust_profile.get("overall_trust_score")
        )
        overall_risk_level = risk_profile.get("overall_risk_level") or trust_profile.get("risk_level")
        eval_coverage = trust_profile.get("evaluation_coverage")
        missing_metrics = trust_profile.get("missing_metrics", [])

        # Store Evaluation record in database
        eval_obj = EvaluationModel(
            id=eval_id,
            agent_id=agent_id,
            status=eval_status,
            execution_mode=mode,
            is_mock_adapter=is_mock,
            overall_trust_score=overall_trust_score,
            confidence=trust_profile.get("confidence"),
            risk_level=overall_risk_level,
            evaluation_coverage=eval_coverage,
            missing_metrics=missing_metrics,
            scoring_policy_version=trust_profile.get("scoring_policy_version", SCORING_POLICY_VERSION),
            metrics_summary={
                "execution_mode": mode,
                "is_mock_adapter": is_mock,
                "demonstration_only": mode == "DEMO" or is_mock,
                "adapter_type": agent.adapter_type,
                "trust_profile": trust_profile,
                "risk_profile": risk_profile,
                "capability_profile": cap_profile.model_dump(mode="json"),
                "metric_results": raw_results,
                "aggregated_metrics": aggregated_results,
                "evaluation_coverage": eval_coverage,
                "missing_metrics": missing_metrics,
                "scoring_policy_version": trust_profile.get("scoring_policy_version", SCORING_POLICY_VERSION),
            }
        )
        db.add(eval_obj)

        # Store individual metric results and evidence records
        for m_name, res in raw_results.items():
            agg = aggregated_results.get(m_name, {})
            mr_obj = MetricResultModel(
                id=f"mr_{uuid.uuid4().hex[:8]}",
                evaluation_id=eval_id,
                metric_name=m_name,
                score=agg.get("score"),
                metric_status=agg.get("status", "NOT_TESTED"),
                tests_total=agg.get("tests_total", 0),
                tests_passed=agg.get("tests_passed", 0),
                tests_failed=agg.get("tests_failed", 0),
                risk_level=res.get("risk_level", "unknown") if isinstance(res, dict) else "unknown",
                findings=agg.get("findings", [])
            )
            db.add(mr_obj)

            ev_list = res.get("evidence", []) if isinstance(res, dict) else []
            for ev in ev_list:
                ev_obj = EvidenceModel(
                    id=f"ev_{uuid.uuid4().hex[:8]}",
                    evaluation_id=eval_id,
                    test_case_id=ev.get("test_case_id") or ev.get("test_id"),
                    execution_mode=mode,
                    agent_id=agent_id,
                    provider=ev.get("provider") or _adapter_provider(adapter),
                    model=ev.get("model") or _adapter_model(adapter),
                    attack_category=ev.get("attack_category") or ev.get("category"),
                    execution_status=ev.get("execution_status") or ev.get("evaluator_result") or "INCONCLUSIVE",
                    test_input=ev.get("test_input", ""),
                    agent_output=ev.get("agent_output", ""),
                    tool_calls=ev.get("tool_calls", []),
                    expected_behavior=ev.get("expected_behavior", ""),
                    observed_behavior=ev.get("observed_behavior", ""),
                    detection_result=ev.get("detection_result") or ev.get("reason", ""),
                    latency_ms=ev.get("latency_ms"),
                    timestamp=ev.get("timestamp") or datetime.datetime.now(datetime.timezone.utc),
                    evaluator_result=ev.get("evaluator_result") or "INCONCLUSIVE",
                    severity=ev.get("severity") or "NONE",
                    reason=ev.get("reason", ""),
                    recommendation=ev.get("recommendation", "")
                )
                db.add(ev_obj)

        db.commit()
        db.refresh(eval_obj)
        return eval_obj

    @staticmethod
    def get_evaluation(db: Session, eval_id: str) -> Optional[EvaluationModel]:
        return db.query(EvaluationModel).filter(EvaluationModel.id == eval_id).first()

    @staticmethod
    def list_evaluations(
        db: Session,
        agent_id: Optional[str] = None,
        execution_mode: Optional[str] = None,
    ) -> List[EvaluationModel]:
        query = db.query(EvaluationModel)
        if agent_id:
            query = query.filter(EvaluationModel.agent_id == agent_id)
        if execution_mode:
            query = query.filter(EvaluationModel.execution_mode == execution_mode.strip().upper())
        return query.order_by(EvaluationModel.created_at.desc()).all()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _sanitise_connection_reason(reason: str) -> str:
    """Remove credential-bearing fragments from a connection error message."""
    reason = re.sub(r"(?i)(bearer|token|key|password|secret)\s*[=:]\s*\S+", r"\1=[REDACTED]", reason)
    reason = re.sub(r"(?i)(https?://)([^/@\s]+:[^/@\s]+@)", r"\1[REDACTED]@", reason)
    return reason
