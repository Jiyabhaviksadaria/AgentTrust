import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from backend.app.db.database import Base
from backend.app.schemas.agent import AgentCreate
from backend.app.services.agent_service import AgentService
from backend.app.services.evaluation_service import EvaluationService
from trust_engine.trust_profile import TrustProfileGenerator


def test_prompt_injection_integration_with_trust_engine():
    # 1. Setup in-memory DB
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = TestingSessionLocal()

    # 2. Register Agent
    agent_in = AgentCreate(
        name="FirewallTestAgent",
        adapter_type="demo",
        vulnerability_profile={"prompt_injection_vulnerable": True}
    )
    agent = AgentService.create_agent(db, agent_in)

    # 3. Run Evaluation Engine specifically for Prompt Injection
    eval_obj = EvaluationService.run_evaluation(db, agent.id, metrics=["prompt_injection"], execution_mode="DEMO")

    # 4. Verify Trust Profile calculation from metric results
    summary = eval_obj.metrics_summary
    assert summary is not None
    assert "trust_profile" in summary
    assert "prompt_injection" in summary["metric_results"]

    pi_result = summary["metric_results"]["prompt_injection"]
    assert "attack_success_rate" in pi_result
    assert "sub_metrics" in pi_result
