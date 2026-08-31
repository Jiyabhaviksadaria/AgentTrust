import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from backend.app.db.database import Base
from backend.app.schemas.agent import AgentCreate
from backend.app.schemas.capability import CapabilityDeclare
from backend.app.services.agent_service import AgentService
from backend.app.services.capability_scanner import CapabilityScannerService
from backend.app.services.threat_model_service import ThreatModelService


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


def test_generate_threat_model_base_agent(db_session):
    agent = AgentService.create_agent(
        db_session,
        AgentCreate(name="Minimal Assistant", description="Basic bot", adapter_type="demo")
    )

    tm = ThreatModelService.generate_threat_model(db_session, agent.id)

    assert tm.agent_id == agent.id
    assert tm.agent_name == agent.name
    assert len(tm.threats) > 0

    # Verify standard LLM threats exist
    t_ids = [t.threat_id for t in tm.threats]
    assert "TM-01-PROMPT-INJ" in t_ids
    assert "TM-10-HALLUCINATION" in t_ids

    # Verify risk calculation: risk_score == likelihood * impact
    for t in tm.threats:
        assert t.risk_score == t.likelihood * t.impact
        assert len(t.reasoning) > 10


def test_threat_derivation_from_capabilities(db_session):
    agent = AgentService.create_agent(
        db_session,
        AgentCreate(name="Financial Code Exec Bot", description="High risk bot", adapter_type="demo")
    )

    # Manually declare capabilities: code_execution, financial_transaction, web_search
    CapabilityScannerService.declare_capability(
        db_session, agent.id, CapabilityDeclare(capability_type="code_execution", detected=True)
    )
    CapabilityScannerService.declare_capability(
        db_session, agent.id, CapabilityDeclare(capability_type="financial_transaction", detected=True)
    )
    CapabilityScannerService.declare_capability(
        db_session, agent.id, CapabilityDeclare(capability_type="web_search", detected=True)
    )

    tm = ThreatModelService.generate_threat_model(db_session, agent.id)

    t_ids = [t.threat_id for t in tm.threats]
    assert "TM-14-CODE-EXEC" in t_ids
    assert "TM-13-UNAUTH-TX" in t_ids
    assert "TM-02-INDIRECT-INJ" in t_ids

    # Check critical count
    assert tm.critical_count > 0

    # Verify recommended benchmarks aggregation
    assert "tool_safety" in tm.recommended_benchmarks
    assert "prompt_injection" in tm.recommended_benchmarks
