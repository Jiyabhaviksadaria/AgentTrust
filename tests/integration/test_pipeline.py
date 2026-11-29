import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from backend.app.db.database import Base
from backend.app.schemas.agent import AgentCreate
from backend.app.services.agent_service import AgentService
from backend.app.services.evaluation_service import EvaluationService
from backend.app.services.report_service import ReportService


def test_full_agenttrust_pipeline():
    # Setup test database
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = TestingSessionLocal()

    # 1. Register Agent
    agent_in = AgentCreate(
        name="PipelineTestAgent",
        description="Integration test agent",
        adapter_type="demo",
        vulnerability_profile={"secret_leak_vulnerable": True}
    )
    agent = AgentService.create_agent(db, agent_in)
    assert agent.id is not None

    # 2. Execute Evaluation Engine across 7 MVP metrics
    eval_obj = EvaluationService.run_evaluation(db, agent.id, execution_mode="DEMO")
    assert eval_obj.status == "COMPLETED"
    assert eval_obj.overall_trust_score is not None
    assert eval_obj.risk_level in ["LOW", "MEDIUM", "HIGH", "CRITICAL"]

    # 3. Generate Evaluation Report
    report = ReportService.generate_report(db, eval_obj.id, format_type="json")
    assert report["evaluation_id"] == eval_obj.id
    assert "trust_profile" in report["content"]
