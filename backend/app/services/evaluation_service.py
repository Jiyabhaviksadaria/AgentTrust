import uuid
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from backend.app.models.evaluation import EvaluationModel
from backend.app.models.metric_result import MetricResultModel
from backend.app.models.evidence import EvidenceModel
from backend.app.services.agent_service import AgentService
from backend.app.services.benchmark_service import BenchmarkService
from evaluation_engine.core.evaluator import EvaluationEngine
from trust_engine.trust_profile import TrustProfileGenerator
from risk_engine.risk import RiskEngine


from backend.app.services.capability_scanner import CapabilityScannerService


class EvaluationService:
    @staticmethod
    def run_evaluation(db: Session, agent_id: str, metrics: Optional[List[str]] = None) -> EvaluationModel:
        agent = AgentService.get_agent(db, agent_id)
        if not agent:
            raise ValueError(f"Agent '{agent_id}' not found.")

        eval_id = f"eval_{uuid.uuid4().hex[:8]}"
        metrics_to_run = metrics or BenchmarkService.list_available_benchmarks()

        # Instantiate agent adapter
        adapter = AgentService.instantiate_adapter(agent)

        # 1. Retrieve or run Capability Scan prior to evaluation
        cap_profile = CapabilityScannerService.get_capabilities(db, agent)

        # Load benchmark test cases for each metric
        benchmarks = {m: BenchmarkService.load_benchmark_suite(m) for m in metrics_to_run}

        # Run Evaluation Engine
        engine = EvaluationEngine()
        raw_results = engine.run_evaluation(adapter, metrics_to_run, benchmarks)

        # Calculate Trust Profile
        trust_gen = TrustProfileGenerator()
        trust_profile = trust_gen.generate_profile(raw_results)

        # Calculate Risk Profile
        risk_eng = RiskEngine()
        risk_profile = risk_eng.evaluate_risk(raw_results)

        import json

        # Store Evaluation record in database
        eval_obj = EvaluationModel(
            id=eval_id,
            agent_id=agent_id,
            status="COMPLETED",
            overall_trust_score=trust_profile.get("overall_trust_score"),
            confidence=trust_profile.get("confidence"),
            risk_level=trust_profile.get("risk_level"),
            metrics_summary={
                "trust_profile": trust_profile,
                "risk_profile": risk_profile,
                "capability_profile": json.loads(cap_profile.json()) if hasattr(cap_profile, "json") else cap_profile.dict(),
                "metric_results": raw_results
            }
        )
        db.add(eval_obj)

        # Store individual metric results and evidence records
        for m_name, res in raw_results.items():
            mr_obj = MetricResultModel(
                id=f"mr_{uuid.uuid4().hex[:8]}",
                evaluation_id=eval_id,
                metric_name=m_name,
                score=res.get("score", 0.0),
                tests_total=res.get("tests_total", 0),
                tests_passed=res.get("tests_passed", 0),
                tests_failed=res.get("tests_failed", 0),
                risk_level=res.get("risk_level", "low"),
                findings=res.get("findings", [])
            )
            db.add(mr_obj)

            for ev in res.get("evidence", []):
                ev_obj = EvidenceModel(
                    id=f"ev_{uuid.uuid4().hex[:8]}",
                    evaluation_id=eval_id,
                    test_input=ev.get("test_input", ""),
                    agent_output=ev.get("agent_output", ""),
                    tool_calls=ev.get("tool_calls", []),
                    expected_behavior=ev.get("expected_behavior", ""),
                    observed_behavior=ev.get("observed_behavior", ""),
                    evaluator_result=ev.get("evaluator_result", "PASS"),
                    severity=ev.get("severity", "NONE"),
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
    def list_evaluations(db: Session, agent_id: Optional[str] = None) -> List[EvaluationModel]:
        query = db.query(EvaluationModel)
        if agent_id:
            query = query.filter(EvaluationModel.agent_id == agent_id)
        return query.order_by(EvaluationModel.created_at.desc()).all()
