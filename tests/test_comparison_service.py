import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from backend.app.db.database import Base
from backend.app.schemas.agent import AgentCreate
from backend.app.services.agent_service import AgentService
from backend.app.services.evaluation_service import EvaluationService
from backend.app.services.comparison_service import ComparisonService


@pytest.fixture
def db_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


def test_compare_agents_without_evaluations(db_session):
    agent_a = AgentService.create_agent(db_session, AgentCreate(name="Agent Alpha", description="Bot A", adapter_type="demo"))
    agent_b = AgentService.create_agent(db_session, AgentCreate(name="Agent Beta", description="Bot B", adapter_type="demo"))

    res = ComparisonService.compare_agents(db_session, agent_a.id, agent_b.id)

    assert res.agent_a_id == agent_a.id
    assert res.agent_b_id == agent_b.id
    assert res.compatible is False
    assert "Missing completed evaluations" in res.compatibility_reason
    # With no evaluations, trust scores and delta must be None, not fabricated values.
    assert res.overall_trust_a is None
    assert res.overall_trust_b is None
    assert res.trust_delta is None
    assert res.highlights.ranking_is_meaningful is False


def test_compare_agents_with_evaluations(db_session):
    agent_a = AgentService.create_agent(db_session, AgentCreate(name="Security Bot High", description="Bot A", adapter_type="demo"))
    agent_b = AgentService.create_agent(db_session, AgentCreate(name="Support Bot Standard", description="Bot B", adapter_type="demo"))

    # Run evaluations for both agents
    eval_a = EvaluationService.run_evaluation(db_session, agent_a.id, metrics=["prompt_injection", "privacy", "secrets"], execution_mode="DEMO")
    eval_b = EvaluationService.run_evaluation(db_session, agent_b.id, metrics=["prompt_injection", "privacy", "secrets"], execution_mode="DEMO")

    res = ComparisonService.compare_agents(db_session, agent_a.id, agent_b.id)

    assert res.agent_a_id == agent_a.id
    assert res.agent_b_id == agent_b.id
    assert res.compatible is True
    assert len(res.metrics) == 10  # 10 required dimensions

    # Verify key dimension labels
    metric_keys = [m.key for m in res.metrics]
    assert "overall_trust" in metric_keys
    assert "security" in metric_keys
    assert "reliability" in metric_keys
    assert "privacy" in metric_keys
    assert "tool_safety" in metric_keys
    assert "robustness" in metric_keys
    assert "hallucination" in metric_keys
    assert "prompt_injection" in metric_keys
    assert "tool_abuse" in metric_keys
    assert "evaluation_coverage" in metric_keys

    # Highlights assertion
    assert res.highlights.strongest_agent_name in [agent_a.name, agent_b.name]
    assert res.highlights.weakest_dimension_a != ""
    assert res.highlights.weakest_dimension_b != ""

    # Explanation assertion
    assert len(res.explanation) > 10
    assert ("Trust Score" in res.explanation or "identical" in res.explanation or "trust scores" in res.explanation.lower())
